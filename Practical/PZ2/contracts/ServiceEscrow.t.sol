// SPDX-License-Identifier: MIT
pragma solidity ^0.8.39;

import {Test} from "forge-std/Test.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {Pausable} from "@openzeppelin/contracts/utils/Pausable.sol";
import {ServiceEscrow} from "./ServiceEscrow.sol";
import {PaymentToken} from "./PaymentToken.sol";
import {ReputationRegistry} from "./ReputationRegistry.sol";

/// @dev Тестовий токен, який не переказує депозит.
contract ShortTransferToken is ERC20 {
    constructor() ERC20("Test Token", "TEST") {}

    function transferFrom(
        address,
        address,
        uint256
    ) public pure override returns (bool) {
        return true;
    }
}

contract ServiceEscrowTest is Test {
    PaymentToken private token;
    ReputationRegistry private registry;
    ServiceEscrow private escrow;

    address private customer;
    address private provider;
    address private arbiter;
    address private stranger;

    uint256 private constant AMOUNT = 100 ether;
    uint64 private constant REVIEW_PERIOD = 2 days;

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
        ServiceEscrow.Status status,
        uint256 customerAmount,
        uint256 providerAmount
    );

    event Withdrawal(
        address indexed account,
        uint256 amount
    );

    function setUp() public {
        customer = makeAddr("customer");
        provider = makeAddr("provider");
        arbiter = makeAddr("arbiter");
        stranger = makeAddr("stranger");

        token = new PaymentToken(address(this));
        registry = new ReputationRegistry(address(this));

        escrow = new ServiceEscrow(
            address(token),
            address(registry),
            address(this),
            arbiter,
            REVIEW_PERIOD
        );

        registry.grantRole(
            registry.ESCROW_ROLE(), address(escrow)
        );

        vm.prank(customer);
        registry.register();

        vm.prank(provider);
        registry.register();

        token.mint(customer, 1000 ether);

        vm.prank(customer);
        token.approve(address(escrow), type(uint256).max);
    }

    function _funded() private returns (uint256) {
        vm.prank(customer);

        return escrow.createDeal(
            provider, AMOUNT,
            block.timestamp + 1 hours,
            "Software development"
        );
    }

    function _delivered() private returns (uint256 id) {
        id = _funded();

        vm.prank(provider);
        escrow.markDelivered(id);
    }

    function _disputed() private returns (uint256 id) {
        id = _delivered();

        vm.prank(customer);
        escrow.openDispute(id);
    }

    function _assertStatus(
        uint256 id,
        ServiceEscrow.Status expected
    ) private view {
        assertEq(
            uint256(escrow.getDeal(id).status),
            uint256(expected)
        );
    }

    function test_InitialConfiguration() public view {
        assertEq(address(escrow.paymentToken()), address(token));
        assertEq(
            address(escrow.reputationRegistry()),
            address(registry)
        );
        assertEq(uint256(escrow.reviewPeriod()), REVIEW_PERIOD);
        assertEq(escrow.dealCount(), 0);
        assertTrue(escrow.hasRole(escrow.ARBITER_ROLE(), arbiter));
        assertFalse(escrow.paused());
    }

    function test_InvalidTokenRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidAddress.selector);

        new ServiceEscrow(
            address(0), address(registry),
            address(this), arbiter, REVIEW_PERIOD
        );
    }

    function test_InvalidRegistryRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidAddress.selector);

        new ServiceEscrow(
            address(token), address(0),
            address(this), arbiter, REVIEW_PERIOD
        );
    }

    function test_InvalidAdminRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidAddress.selector);

        new ServiceEscrow(
            address(token), address(registry),
            address(0), arbiter, REVIEW_PERIOD
        );
    }

    function test_InvalidArbiterRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidAddress.selector);

        new ServiceEscrow(
            address(token), address(registry),
            address(this), address(0), REVIEW_PERIOD
        );
    }

    function test_ZeroReviewPeriodRejected() public {
        vm.expectRevert(
            ServiceEscrow.InvalidReviewPeriod.selector
        );

        new ServiceEscrow(
            address(token), address(registry),
            address(this), arbiter, 0
        );
    }

    function test_CreateDeal() public {
        uint256 deadline = block.timestamp + 1 hours;

        vm.expectEmit(true, true, true, true, address(escrow));

        emit DealCreated(
            1, customer, provider, AMOUNT, deadline
        );

        uint256 id = _funded();

        assertEq(id, 1);
        assertEq(escrow.dealCount(), 1);
        assertEq(token.balanceOf(address(escrow)), AMOUNT);
        assertEq(token.balanceOf(customer), 900 ether);
        assertEq(escrow.getDeal(id).customer, customer);
        assertEq(escrow.getDeal(id).provider, provider);

        _assertStatus(id, ServiceEscrow.Status.Funded);
    }

    function test_ZeroProviderRejected() public {
        vm.expectRevert(
            ServiceEscrow.InvalidParticipants.selector
        );

        vm.prank(customer);

        escrow.createDeal(
            address(0), AMOUNT,
            block.timestamp + 1 hours, "Service"
        );
    }

    function test_SelfDealRejected() public {
        vm.expectRevert(
            ServiceEscrow.InvalidParticipants.selector
        );

        vm.prank(customer);

        escrow.createDeal(
            customer, AMOUNT,
            block.timestamp + 1 hours, "Service"
        );
    }

    function test_ZeroAmountRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidAmount.selector);

        vm.prank(customer);

        escrow.createDeal(
            provider, 0,
            block.timestamp + 1 hours, "Service"
        );
    }

    function test_InvalidDeadlineRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidDeadline.selector);

        vm.prank(customer);

        escrow.createDeal(
            provider, AMOUNT, block.timestamp, "Service"
        );
    }

    function test_EmptyDescriptionRejected() public {
        vm.expectRevert(
            ServiceEscrow.InvalidDescription.selector
        );

        vm.prank(customer);

        escrow.createDeal(
            provider, AMOUNT, block.timestamp + 1 hours, ""
        );
    }

    function test_LongDescriptionRejected() public {
        string memory description = new string(257);

        vm.expectRevert(
            ServiceEscrow.InvalidDescription.selector
        );

        vm.prank(customer);

        escrow.createDeal(
            provider, AMOUNT,
            block.timestamp + 1 hours, description
        );
    }

    function test_UnregisteredCustomerRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                ServiceEscrow.NotRegistered.selector, stranger
            )
        );

        vm.prank(stranger);

        escrow.createDeal(
            provider, AMOUNT,
            block.timestamp + 1 hours, "Service"
        );
    }

    function test_UnregisteredProviderRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                ServiceEscrow.NotRegistered.selector, stranger
            )
        );

        vm.prank(customer);

        escrow.createDeal(
            stranger, AMOUNT,
            block.timestamp + 1 hours, "Service"
        );
    }

    function test_UnexpectedDepositRejected() public {
        ShortTransferToken shortToken = new ShortTransferToken();

        ServiceEscrow other = new ServiceEscrow(
            address(shortToken),
            address(registry),
            address(this),
            arbiter,
            REVIEW_PERIOD
        );

        vm.expectRevert(ServiceEscrow.UnexpectedDeposit.selector);

        vm.prank(customer);

        other.createDeal(
            provider, AMOUNT,
            block.timestamp + 1 hours, "Service"
        );

        assertEq(other.dealCount(), 0);
    }

    function test_DealNotFound() public {
        vm.expectRevert(ServiceEscrow.DealNotFound.selector);
        escrow.getDeal(1);
    }

    function test_MarkDelivered() public {
        uint256 id = _funded();

        vm.expectEmit(true, false, false, true, address(escrow));
        emit DealDelivered(
            id, block.timestamp + REVIEW_PERIOD
        );

        vm.prank(provider);
        escrow.markDelivered(id);

        _assertStatus(id, ServiceEscrow.Status.Delivered);
    }

    function test_UnauthorizedDeliveryRejected() public {
        uint256 id = _funded();

        vm.expectRevert(
            ServiceEscrow.UnauthorizedParticipant.selector
        );

        vm.prank(customer);
        escrow.markDelivered(id);
    }

    function test_RepeatedDeliveryRejected() public {
        uint256 id = _delivered();

        vm.expectRevert(ServiceEscrow.InvalidStatus.selector);

        vm.prank(provider);
        escrow.markDelivered(id);
    }

    function test_DeliveryBeforeDeadline() public {
        uint256 id = _funded();

        vm.warp(escrow.getDeal(id).deadline - 1);

        vm.prank(provider);
        escrow.markDelivered(id);

        _assertStatus(id, ServiceEscrow.Status.Delivered);
    }

    function test_DeliveryAtDeadlineRejected() public {
        uint256 id = _funded();

        vm.warp(escrow.getDeal(id).deadline);

        vm.expectRevert(ServiceEscrow.DeadlineReached.selector);

        vm.prank(provider);
        escrow.markDelivered(id);
    }

    function test_ConfirmCompletion() public {
        uint256 id = _delivered();

        vm.expectEmit(true, false, false, true, address(escrow));

        emit DealSettled(
            id, ServiceEscrow.Status.Completed, 0, AMOUNT
        );

        vm.prank(customer);
        escrow.confirmCompletion(id);

        _assertStatus(id, ServiceEscrow.Status.Completed);

        assertEq(escrow.pendingWithdrawals(provider), AMOUNT);
        assertEq(
            registry.getReputation(provider).completedDeals, 1
        );
    }

    function test_UnauthorizedConfirmationRejected() public {
        uint256 id = _delivered();

        vm.expectRevert(
            ServiceEscrow.UnauthorizedParticipant.selector
        );

        vm.prank(provider);
        escrow.confirmCompletion(id);
    }

    function test_ConfirmationBeforeDeliveryRejected() public {
        uint256 id = _funded();

        vm.expectRevert(ServiceEscrow.InvalidStatus.selector);

        vm.prank(customer);
        escrow.confirmCompletion(id);
    }

    function test_RefundExpired() public {
        uint256 id = _funded();

        vm.warp(escrow.getDeal(id).deadline);

        vm.expectEmit(true, false, false, true, address(escrow));

        emit DealSettled(
            id, ServiceEscrow.Status.Refunded, AMOUNT, 0
        );

        escrow.refundExpired(id);

        _assertStatus(id, ServiceEscrow.Status.Refunded);

        assertEq(escrow.pendingWithdrawals(customer), AMOUNT);
        assertEq(
            registry.getReputation(customer).refundedDeals, 1
        );
    }

    function test_EarlyRefundRejected() public {
        uint256 id = _funded();

        vm.warp(escrow.getDeal(id).deadline - 1);

        vm.expectRevert(
            ServiceEscrow.DeadlineNotReached.selector
        );

        escrow.refundExpired(id);
    }

    function test_RefundDeliveredDealRejected() public {
        uint256 id = _delivered();

        vm.expectRevert(ServiceEscrow.InvalidStatus.selector);
        escrow.refundExpired(id);
    }

    function test_CompleteAfterReview() public {
        uint256 id = _delivered();

        vm.warp(escrow.getDeal(id).reviewDeadline);

        escrow.completeAfterReview(id);

        _assertStatus(id, ServiceEscrow.Status.Completed);
        assertEq(escrow.pendingWithdrawals(provider), AMOUNT);
    }

    function test_EarlyReviewCompletionRejected() public {
        uint256 id = _delivered();

        vm.warp(escrow.getDeal(id).reviewDeadline - 1);

        vm.expectRevert(
            ServiceEscrow.ReviewPeriodNotEnded.selector
        );

        escrow.completeAfterReview(id);
    }

    function test_ReviewCompletionBeforeDeliveryRejected() public {
        uint256 id = _funded();

        vm.expectRevert(ServiceEscrow.InvalidStatus.selector);
        escrow.completeAfterReview(id);
    }

    function test_CustomerOpensDispute() public {
        uint256 id = _delivered();

        vm.expectEmit(true, true, false, true, address(escrow));
        emit DisputeOpened(id, customer);

        vm.prank(customer);
        escrow.openDispute(id);

        _assertStatus(id, ServiceEscrow.Status.Disputed);
    }

    function test_ProviderOpensDispute() public {
        uint256 id = _delivered();

        vm.warp(escrow.getDeal(id).reviewDeadline - 1);

        vm.prank(provider);
        escrow.openDispute(id);

        _assertStatus(id, ServiceEscrow.Status.Disputed);
    }

    function test_StrangerDisputeRejected() public {
        uint256 id = _delivered();

        vm.expectRevert(
            ServiceEscrow.UnauthorizedParticipant.selector
        );

        vm.prank(stranger);
        escrow.openDispute(id);
    }

    function test_DisputeBeforeDeliveryRejected() public {
        uint256 id = _funded();

        vm.expectRevert(ServiceEscrow.InvalidStatus.selector);

        vm.prank(customer);
        escrow.openDispute(id);
    }

    function test_LateDisputeRejected() public {
        uint256 id = _delivered();

        vm.warp(escrow.getDeal(id).reviewDeadline);

        vm.expectRevert(
            ServiceEscrow.ReviewPeriodEnded.selector
        );

        vm.prank(customer);
        escrow.openDispute(id);
    }

    function test_ResolveDisputeSplit() public {
        uint256 id = _disputed();

        vm.expectEmit(true, false, false, true, address(escrow));

        emit DealSettled(
            id, ServiceEscrow.Status.Resolved,
            40 ether, 60 ether
        );

        vm.prank(arbiter);
        escrow.resolveDispute(id, 6000);

        _assertStatus(id, ServiceEscrow.Status.Resolved);

        assertEq(escrow.pendingWithdrawals(customer), 40 ether);
        assertEq(escrow.pendingWithdrawals(provider), 60 ether);

        assertEq(
            registry.getReputation(provider).resolvedDeals, 1
        );
    }

    function test_ResolveDisputeFullRefund() public {
        uint256 id = _disputed();

        vm.prank(arbiter);
        escrow.resolveDispute(id, 0);

        assertEq(escrow.pendingWithdrawals(customer), AMOUNT);
        assertEq(escrow.pendingWithdrawals(provider), 0);
    }

    function test_ResolveDisputeFullPayment() public {
        uint256 id = _disputed();

        vm.prank(arbiter);
        escrow.resolveDispute(id, 10000);

        assertEq(escrow.pendingWithdrawals(customer), 0);
        assertEq(escrow.pendingWithdrawals(provider), AMOUNT);
    }

    function test_InvalidShareRejected() public {
        uint256 id = _disputed();

        vm.expectRevert(ServiceEscrow.InvalidShare.selector);

        vm.prank(arbiter);
        escrow.resolveDispute(id, 10001);
    }

    function test_UnauthorizedResolutionRejected() public {
        uint256 id = _disputed();

        vm.expectRevert(
            abi.encodeWithSelector(
                IAccessControl.AccessControlUnauthorizedAccount.selector,
                stranger,
                escrow.ARBITER_ROLE()
            )
        );

        vm.prank(stranger);
        escrow.resolveDispute(id, 5000);
    }

    function test_CustomerArbiterConflictRejected() public {
        uint256 id = _disputed();

        escrow.grantRole(escrow.ARBITER_ROLE(), customer);

        vm.expectRevert(
            ServiceEscrow.InvalidParticipants.selector
        );

        vm.prank(customer);
        escrow.resolveDispute(id, 5000);
    }

    function test_ProviderArbiterConflictRejected() public {
        uint256 id = _disputed();

        escrow.grantRole(escrow.ARBITER_ROLE(), provider);

        vm.expectRevert(
            ServiceEscrow.InvalidParticipants.selector
        );

        vm.prank(provider);
        escrow.resolveDispute(id, 5000);
    }

    function test_ResolutionWithoutDisputeRejected() public {
        uint256 id = _delivered();

        vm.expectRevert(ServiceEscrow.InvalidStatus.selector);

        vm.prank(arbiter);
        escrow.resolveDispute(id, 5000);
    }

    function test_Withdraw() public {
        uint256 id = _delivered();

        vm.prank(customer);
        escrow.confirmCompletion(id);

        vm.expectEmit(true, false, false, true, address(escrow));
        emit Withdrawal(provider, AMOUNT);

        vm.prank(provider);
        escrow.withdraw();

        assertEq(token.balanceOf(provider), AMOUNT);
        assertEq(escrow.pendingWithdrawals(provider), 0);
        assertEq(token.balanceOf(address(escrow)), 0);
    }

    function test_EmptyWithdrawalRejected() public {
        vm.expectRevert(
            ServiceEscrow.NothingToWithdraw.selector
        );

        vm.prank(provider);
        escrow.withdraw();
    }

    function test_DoubleWithdrawalRejected() public {
        uint256 id = _delivered();

        vm.prank(customer);
        escrow.confirmCompletion(id);

        vm.prank(provider);
        escrow.withdraw();

        vm.expectRevert(
            ServiceEscrow.NothingToWithdraw.selector
        );

        vm.prank(provider);
        escrow.withdraw();
    }

    function test_PauseAndUnpause() public {
        escrow.pause();
        assertTrue(escrow.paused());

        vm.expectRevert(Pausable.EnforcedPause.selector);
        _funded();

        escrow.unpause();
        assertFalse(escrow.paused());

        assertEq(_funded(), 1);
    }

    function test_UnauthorizedPauseRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                IAccessControl.AccessControlUnauthorizedAccount.selector,
                stranger,
                escrow.DEFAULT_ADMIN_ROLE()
            )
        );

        vm.prank(stranger);
        escrow.pause();
    }

    function test_WithdrawalDuringPause() public {
        uint256 id = _delivered();

        escrow.pause();

        vm.prank(customer);
        escrow.confirmCompletion(id);

        vm.prank(provider);
        escrow.withdraw();

        assertEq(token.balanceOf(provider), AMOUNT);
    }

    function test_Pagination() public {
        _funded();
        _funded();

        ServiceEscrow.Deal[] memory page =
            escrow.getDeals(0, 1);

        assertEq(page.length, 1);
        assertEq(page[0].id, 1);

        page = escrow.getDeals(1, 10);

        assertEq(page.length, 1);
        assertEq(page[0].id, 2);
    }

    function test_EmptyPage() public view {
        ServiceEscrow.Deal[] memory page =
            escrow.getDeals(0, 10);

        assertEq(page.length, 0);
    }

    function test_ZeroPageSizeRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidPageSize.selector);
        escrow.getDeals(0, 0);
    }

    function test_OversizedPageRejected() public {
        vm.expectRevert(ServiceEscrow.InvalidPageSize.selector);
        escrow.getDeals(0, 101);
    }
}
