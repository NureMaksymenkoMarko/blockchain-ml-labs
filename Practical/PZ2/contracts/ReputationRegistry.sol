// SPDX-License-Identifier: MIT
pragma solidity ^0.8.39;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {IReputationRegistry} from "./interfaces/IReputationRegistry.sol";

/// @title ReputationRegistry
/// @notice Реєстрація користувачів та облік результатів угод.
contract ReputationRegistry is AccessControl, IReputationRegistry {
    /// @notice Роль авторизованого контракту Escrow.
    bytes32 public constant ESCROW_ROLE =
        keccak256("ESCROW_ROLE");

    /// @notice Максимальна кількість записів на сторінці.
    uint256 public constant MAX_PAGE_SIZE = 100;

    struct Reputation {
        bool registered;
        uint80 completedDeals;
        uint80 refundedDeals;
        uint80 resolvedDeals;
    }

    mapping(address => Reputation) private reputations;
    mapping(address => mapping(uint256 => bool))
        public recordedDeals;

    address[] private users;

    error InvalidAddress();
    error AlreadyRegistered();
    error NotRegistered(address account);
    error OutcomeAlreadyRecorded();
    error InvalidPageSize();
    error InvalidParticipants();

    event UserRegistered(address indexed account);

    event ReputationUpdated(
        address indexed escrow,
        uint256 indexed dealId,
        address indexed account,
        Outcome outcome
    );

    /// @notice Призначає адміністратора реєстру.
    constructor(address admin) {
        if (admin == address(0)) {
            revert InvalidAddress();
        }

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    /// @notice Реєструє нового користувача.
    function register() external {
        if (reputations[msg.sender].registered) {
            revert AlreadyRegistered();
        }

        reputations[msg.sender].registered = true;
        users.push(msg.sender);

        emit UserRegistered(msg.sender);
    }

    /// @inheritdoc IReputationRegistry
    function isRegistered(address account)
        external view override returns (bool)
    {
        return reputations[account].registered;
    }

    /// @inheritdoc IReputationRegistry
    function recordOutcome(
        uint256 dealId,
        address customer,
        address provider,
        Outcome outcome
    ) external override onlyRole(ESCROW_ROLE) {
        if (customer == provider) {
            revert InvalidParticipants();
        }

        if (!reputations[customer].registered) {
            revert NotRegistered(customer);
        }

        if (!reputations[provider].registered) {
            revert NotRegistered(provider);
        }

        if (recordedDeals[msg.sender][dealId]) {
            revert OutcomeAlreadyRecorded();
        }

        recordedDeals[msg.sender][dealId] = true;

        _updateReputation(customer, outcome);
        _updateReputation(provider, outcome);

        emit ReputationUpdated(
            msg.sender, dealId, customer, outcome
        );

        emit ReputationUpdated(
            msg.sender, dealId, provider, outcome
        );
    }

    /// @notice Повертає репутацію користувача.
    function getReputation(address account)
        external view returns (Reputation memory)
    {
        if (!reputations[account].registered) {
            revert NotRegistered(account);
        }

        return reputations[account];
    }

    /// @notice Повертає загальну кількість користувачів.
    function getUserCount()
        external view returns (uint256)
    {
        return users.length;
    }

    /// @notice Повертає обмежену сторінку користувачів.
    function getUsers(uint256 offset, uint256 limit)
        external view returns (address[] memory result)
    {
        if (limit == 0 || limit > MAX_PAGE_SIZE) {
            revert InvalidPageSize();
        }

        if (offset >= users.length) {
            return new address[](0);
        }

        uint256 size = users.length - offset;

        if (size > limit) {
            size = limit;
        }

        result = new address[](size);

        for (uint256 i; i < size; ++i) {
            result[i] = users[offset + i];
        }
    }

    /// @dev Оновлює статистику відповідно до результату угоди.
    function _updateReputation(
        address account,
        Outcome outcome
    ) private {
        Reputation storage reputation = reputations[account];

        if (outcome == Outcome.Completed) {
            ++reputation.completedDeals;
        } else if (outcome == Outcome.Refunded) {
            ++reputation.refundedDeals;
        } else {
            ++reputation.resolvedDeals;
        }
    }
}
