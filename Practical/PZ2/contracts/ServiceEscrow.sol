// SPDX-License-Identifier: MIT
pragma solidity ^0.8.39;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {Pausable} from "@openzeppelin/contracts/utils/Pausable.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {IReputationRegistry} from "./interfaces/IReputationRegistry.sol";

/// @title ServiceEscrow
/// @notice Безпечна оплата послуг із підтримкою арбітражу.
contract ServiceEscrow is AccessControl, Pausable, ReentrancyGuard {
    using SafeERC20 for IERC20;

    bytes32 public constant ARBITER_ROLE =
        keccak256("ARBITER_ROLE");

    uint256 public constant MAX_PAGE_SIZE = 100;
    uint256 public constant BPS = 10_000;
    uint256 public constant MAX_DESCRIPTION_LENGTH = 256;

    enum Status {
        Funded,
        Delivered,
        Disputed,
        Completed,
        Refunded,
        Resolved
    }

    struct Deal {
        uint256 id;
        address customer;
        address provider;
        Status status;
        uint256 amount;
        uint256 deadline;
        uint256 reviewDeadline;
        string description;
    }

    IERC20 public immutable paymentToken;
    IReputationRegistry public immutable reputationRegistry;
    uint64 public immutable reviewPeriod;

    uint256 public dealCount;

    mapping(uint256 => Deal) private deals;
    mapping(address => uint256) public pendingWithdrawals;

    error InvalidAddress();
    error InvalidAmount();
    error InvalidDeadline();
    error InvalidReviewPeriod();
    error InvalidDescription();
    error InvalidParticipants();
    error NotRegistered(address account);
    error DealNotFound();
    error InvalidStatus();
    error UnauthorizedParticipant();
    error DeadlineReached();
    error DeadlineNotReached();
    error ReviewPeriodEnded();
    error ReviewPeriodNotEnded();
    error InvalidShare();
    error NothingToWithdraw();
    error InvalidPageSize();
    error UnexpectedDeposit();

    event DealCreated(
        uint256 indexed dealId,
        address indexed customer,
        address indexed provider,
        uint256 amount,
        uint256 deadline
    );

    event DealDelivered(
        uint256 indexed dealId,
        uint256 reviewDeadline
    );

    event DisputeOpened(
        uint256 indexed dealId,
        address indexed openedBy
    );

    event DealSettled(
        uint256 indexed dealId,
        Status status,
        uint256 customerAmount,
        uint256 providerAmount
    );

    event Withdrawal(
        address indexed account,
        uint256 amount
    );

    /// @notice Ініціалізує систему оплати послуг.
    /// @param token Адреса платіжного токена.
    /// @param registry Адреса реєстру репутації.
    /// @param admin Адреса адміністратора.
    /// @param arbiter Адреса арбітра.
    /// @param period Тривалість перевірки послуги в секундах.
    constructor(
        address token,
        address registry,
        address admin,
        address arbiter,
        uint64 period
    ) {
        if (
            token.code.length == 0 ||
            registry.code.length == 0 ||
            admin == address(0) ||
            arbiter == address(0)
        ) {
            revert InvalidAddress();
        }

        if (period == 0) {
            revert InvalidReviewPeriod();
        }

        paymentToken = IERC20(token);
        reputationRegistry = IReputationRegistry(registry);
        reviewPeriod = period;

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(ARBITER_ROLE, arbiter);
    }

    /// @notice Створює угоду та приймає депозит.
    function createDeal(
        address provider,
        uint256 amount,
        uint256 deadline,
        string calldata description
    ) external whenNotPaused nonReentrant returns (uint256 id) {
        if (provider == address(0) || provider == msg.sender) {
            revert InvalidParticipants();
        }

        if (amount == 0) {
            revert InvalidAmount();
        }

        if (deadline <= block.timestamp) {
            revert InvalidDeadline();
        }

        if (
            bytes(description).length == 0 ||
            bytes(description).length > MAX_DESCRIPTION_LENGTH
        ) {
            revert InvalidDescription();
        }

        if (!reputationRegistry.isRegistered(msg.sender)) {
            revert NotRegistered(msg.sender);
        }

        if (!reputationRegistry.isRegistered(provider)) {
            revert NotRegistered(provider);
        }

        id = ++dealCount;

        deals[id] = Deal({
            id: id,
            customer: msg.sender,
            provider: provider,
            amount: amount,
            deadline: deadline,
            reviewDeadline: 0,
            status: Status.Funded,
            description: description
        });

        uint256 balanceBefore =
            paymentToken.balanceOf(address(this));

        paymentToken.safeTransferFrom(
            msg.sender,
            address(this),
            amount
        );

        if (
            paymentToken.balanceOf(address(this))
                != balanceBefore + amount
        ) {
            revert UnexpectedDeposit();
        }

        emit DealCreated(
            id, msg.sender, provider, amount, deadline
        );
    }

    /// @notice Виконавець повідомляє про виконання послуги.
    function markDelivered(uint256 dealId)
        external nonReentrant
    {
        Deal storage deal = _getDeal(dealId);

        if (msg.sender != deal.provider) {
            revert UnauthorizedParticipant();
        }

        if (deal.status != Status.Funded) {
            revert InvalidStatus();
        }

        if (block.timestamp >= deal.deadline) {
            revert DeadlineReached();
        }

        deal.status = Status.Delivered;
        deal.reviewDeadline = block.timestamp + reviewPeriod;

        emit DealDelivered(dealId, deal.reviewDeadline);
    }

    /// @notice Замовник підтверджує виконання послуги.
    function confirmCompletion(uint256 dealId)
        external nonReentrant
    {
        Deal storage deal = _getDeal(dealId);

        if (msg.sender != deal.customer) {
            revert UnauthorizedParticipant();
        }

        if (deal.status != Status.Delivered) {
            revert InvalidStatus();
        }

        _settle(
            deal,
            Status.Completed,
            0,
            deal.amount,
            IReputationRegistry.Outcome.Completed
        );
    }

    /// @notice Повертає депозит за простроченою угодою.
    function refundExpired(uint256 dealId)
        external nonReentrant
    {
        Deal storage deal = _getDeal(dealId);

        if (deal.status != Status.Funded) {
            revert InvalidStatus();
        }

        if (block.timestamp < deal.deadline) {
            revert DeadlineNotReached();
        }

        _settle(
            deal,
            Status.Refunded,
            deal.amount,
            0,
            IReputationRegistry.Outcome.Refunded
        );
    }

    /// @notice Завершує угоду після закінчення перевірки.
    function completeAfterReview(uint256 dealId)
        external nonReentrant
    {
        Deal storage deal = _getDeal(dealId);

        if (deal.status != Status.Delivered) {
            revert InvalidStatus();
        }

        if (block.timestamp < deal.reviewDeadline) {
            revert ReviewPeriodNotEnded();
        }

        _settle(
            deal,
            Status.Completed,
            0,
            deal.amount,
            IReputationRegistry.Outcome.Completed
        );
    }

    /// @notice Відкриває спір протягом періоду перевірки.
    function openDispute(uint256 dealId)
        external nonReentrant
    {
        Deal storage deal = _getDeal(dealId);

        if (
            msg.sender != deal.customer &&
            msg.sender != deal.provider
        ) {
            revert UnauthorizedParticipant();
        }

        if (deal.status != Status.Delivered) {
            revert InvalidStatus();
        }

        if (block.timestamp >= deal.reviewDeadline) {
            revert ReviewPeriodEnded();
        }

        deal.status = Status.Disputed;

        emit DisputeOpened(dealId, msg.sender);
    }

    /// @notice Арбітр визначає розподіл депозиту.
    /// @param dealId Ідентифікатор угоди.
    /// @param providerBps Частка виконавця від 0 до 10000.
    function resolveDispute(
        uint256 dealId,
        uint256 providerBps
    ) external onlyRole(ARBITER_ROLE) nonReentrant {
        Deal storage deal = _getDeal(dealId);

        if (
            msg.sender == deal.customer ||
            msg.sender == deal.provider
        ) {
            revert InvalidParticipants();
        }

        if (deal.status != Status.Disputed) {
            revert InvalidStatus();
        }

        if (providerBps > BPS) {
            revert InvalidShare();
        }

        uint256 providerAmount =
            Math.mulDiv(deal.amount, providerBps, BPS);

        uint256 customerAmount =
            deal.amount - providerAmount;

        _settle(
            deal,
            Status.Resolved,
            customerAmount,
            providerAmount,
            IReputationRegistry.Outcome.Resolved
        );
    }

    /// @notice Отримувач самостійно забирає належні кошти.
    function withdraw() external nonReentrant {
        uint256 amount = pendingWithdrawals[msg.sender];

        if (amount == 0) {
            revert NothingToWithdraw();
        }

        pendingWithdrawals[msg.sender] = 0;

        paymentToken.safeTransfer(msg.sender, amount);

        emit Withdrawal(msg.sender, amount);
    }

    /// @notice Призупиняє створення нових угод.
    function pause()
        external onlyRole(DEFAULT_ADMIN_ROLE)
    {
        _pause();
    }

    /// @notice Відновлює створення нових угод.
    function unpause()
        external onlyRole(DEFAULT_ADMIN_ROLE)
    {
        _unpause();
    }

    /// @notice Повертає дані окремої угоди.
    function getDeal(uint256 dealId)
        external view returns (Deal memory)
    {
        return _getDeal(dealId);
    }

    /// @notice Повертає обмежену сторінку угод.
    function getDeals(uint256 offset, uint256 limit)
        external view returns (Deal[] memory result)
    {
        if (limit == 0 || limit > MAX_PAGE_SIZE) {
            revert InvalidPageSize();
        }

        if (offset >= dealCount) {
            return new Deal[](0);
        }

        uint256 size = dealCount - offset;

        if (size > limit) {
            size = limit;
        }

        result = new Deal[](size);

        for (uint256 i; i < size; ++i) {
            result[i] = deals[offset + i + 1];
        }
    }

    /// @dev Перевіряє наявність угоди.
    function _getDeal(uint256 dealId)
        private view returns (Deal storage deal)
    {
        deal = deals[dealId];

        if (deal.id == 0) {
            revert DealNotFound();
        }
    }

    /// @dev Завершує угоду, нараховує виплати та репутацію.
    function _settle(
        Deal storage deal,
        Status status,
        uint256 customerAmount,
        uint256 providerAmount,
        IReputationRegistry.Outcome outcome
    ) private {
        deal.status = status;

        if (customerAmount > 0) {
            pendingWithdrawals[deal.customer] += customerAmount;
        }

        if (providerAmount > 0) {
            pendingWithdrawals[deal.provider] += providerAmount;
        }

        reputationRegistry.recordOutcome(
            deal.id,
            deal.customer,
            deal.provider,
            outcome
        );

        emit DealSettled(
            deal.id,
            status,
            customerAmount,
            providerAmount
        );
    }
}
