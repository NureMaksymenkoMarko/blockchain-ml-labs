// SPDX-License-Identifier: MIT
pragma solidity ^0.8.39;

import {Test} from "forge-std/Test.sol";
import {IAccessControl} from "@openzeppelin/contracts/access/IAccessControl.sol";
import {PaymentToken} from "./PaymentToken.sol";
import {ReputationRegistry} from "./ReputationRegistry.sol";
import {IReputationRegistry} from "./interfaces/IReputationRegistry.sol";

contract PaymentTokenTest is Test {
    PaymentToken private token;

    address private alice;
    address private bob;

    event Transfer(
        address indexed from,
        address indexed to,
        uint256 value
    );

    function setUp() public {
        alice = makeAddr("alice");
        bob = makeAddr("bob");

        token = new PaymentToken(address(this));
    }

    function test_InitialState() public view {
        assertEq(token.name(), "Escrow Payment Token");
        assertEq(token.symbol(), "EPT");
        assertEq(uint256(token.decimals()), 18);
        assertEq(token.totalSupply(), 0);

        assertTrue(
            token.hasRole(token.DEFAULT_ADMIN_ROLE(), address(this))
        );

        assertTrue(
            token.hasRole(token.MINTER_ROLE(), address(this))
        );
    }

    function test_ZeroAdminRejected() public {
        vm.expectRevert(PaymentToken.InvalidAddress.selector);
        new PaymentToken(address(0));
    }

    function test_Mint() public {
        vm.expectEmit(true, true, false, true, address(token));
        emit Transfer(address(0), alice, 100 ether);

        token.mint(alice, 100 ether);

        assertEq(token.balanceOf(alice), 100 ether);
        assertEq(token.totalSupply(), 100 ether);
    }

    function test_UnauthorizedMintRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                IAccessControl.AccessControlUnauthorizedAccount.selector,
                alice,
                token.MINTER_ROLE()
            )
        );

        vm.prank(alice);
        token.mint(alice, 100 ether);
    }

    function test_MintZeroAddressRejected() public {
        vm.expectRevert(PaymentToken.InvalidAddress.selector);
        token.mint(address(0), 100 ether);
    }

    function test_MintZeroAmountRejected() public {
        vm.expectRevert(PaymentToken.InvalidAmount.selector);
        token.mint(alice, 0);
    }

    function test_Transfer() public {
        token.mint(alice, 100 ether);

        vm.prank(alice);
        token.transfer(bob, 40 ether);

        assertEq(token.balanceOf(alice), 60 ether);
        assertEq(token.balanceOf(bob), 40 ether);
        assertEq(token.totalSupply(), 100 ether);
    }

    function test_ApproveAndTransferFrom() public {
        token.mint(alice, 100 ether);

        vm.prank(alice);
        token.approve(bob, 40 ether);

        vm.prank(bob);
        token.transferFrom(alice, bob, 30 ether);

        assertEq(token.balanceOf(alice), 70 ether);
        assertEq(token.balanceOf(bob), 30 ether);
        assertEq(token.allowance(alice, bob), 10 ether);
    }

    function test_MinterRoleRevocation() public {
        bytes32 role = token.MINTER_ROLE();

        token.grantRole(role, alice);

        vm.prank(alice);
        token.mint(bob, 10 ether);

        token.revokeRole(role, alice);

        vm.expectRevert(
            abi.encodeWithSelector(
                IAccessControl.AccessControlUnauthorizedAccount.selector,
                alice,
                role
            )
        );

        vm.prank(alice);
        token.mint(bob, 10 ether);
    }
}

contract ReputationRegistryTest is Test {
    ReputationRegistry private registry;

    address private alice;
    address private bob;
    address private stranger;
    address private escrow;

    event UserRegistered(address indexed account);

    event ReputationUpdated(
        address indexed escrowAddress,
        uint256 indexed dealId,
        address indexed account,
        IReputationRegistry.Outcome outcome
    );

    function setUp() public {
        alice = makeAddr("alice");
        bob = makeAddr("bob");
        stranger = makeAddr("stranger");
        escrow = makeAddr("escrow");

        registry = new ReputationRegistry(address(this));

        registry.grantRole(registry.ESCROW_ROLE(), escrow);

        vm.prank(alice);
        registry.register();

        vm.prank(bob);
        registry.register();
    }

    function test_ZeroAdminRejected() public {
        vm.expectRevert(
            ReputationRegistry.InvalidAddress.selector
        );

        new ReputationRegistry(address(0));
    }

    function test_Registration() public {
        vm.expectEmit(true, false, false, true, address(registry));
        emit UserRegistered(stranger);

        vm.prank(stranger);
        registry.register();

        assertTrue(registry.isRegistered(stranger));
        assertEq(registry.getUserCount(), 3);
    }

    function test_InitialReputation() public view {
        ReputationRegistry.Reputation memory reputation =
            registry.getReputation(alice);

        assertTrue(reputation.registered);
        assertEq(reputation.completedDeals, 0);
        assertEq(reputation.refundedDeals, 0);
        assertEq(reputation.resolvedDeals, 0);

        assertFalse(registry.isRegistered(stranger));
    }

    function test_DuplicateRegistrationRejected() public {
        vm.expectRevert(
            ReputationRegistry.AlreadyRegistered.selector
        );

        vm.prank(alice);
        registry.register();
    }

    function test_UnregisteredReputationRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                ReputationRegistry.NotRegistered.selector,
                stranger
            )
        );

        registry.getReputation(stranger);
    }

    function _record(
        uint256 id,
        IReputationRegistry.Outcome outcome
    ) private {
        vm.prank(escrow);

        registry.recordOutcome(id, alice, bob, outcome);
    }

    function test_CompletedOutcome() public {
        vm.expectEmit(true, true, true, true, address(registry));
        emit ReputationUpdated(
            escrow,
            1,
            alice,
            IReputationRegistry.Outcome.Completed
        );

        vm.expectEmit(true, true, true, true, address(registry));
        emit ReputationUpdated(
            escrow,
            1,
            bob,
            IReputationRegistry.Outcome.Completed
        );

        _record(1, IReputationRegistry.Outcome.Completed);

        assertEq(
            registry.getReputation(alice).completedDeals, 1
        );

        assertEq(
            registry.getReputation(bob).completedDeals, 1
        );

        assertTrue(registry.recordedDeals(escrow, 1));
    }

    function test_RefundedOutcome() public {
        _record(1, IReputationRegistry.Outcome.Refunded);

        assertEq(
            registry.getReputation(alice).refundedDeals, 1
        );

        assertEq(
            registry.getReputation(bob).refundedDeals, 1
        );
    }

    function test_ResolvedOutcome() public {
        _record(1, IReputationRegistry.Outcome.Resolved);

        assertEq(
            registry.getReputation(alice).resolvedDeals, 1
        );

        assertEq(
            registry.getReputation(bob).resolvedDeals, 1
        );
    }

    function test_UnauthorizedOutcomeRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                IAccessControl.AccessControlUnauthorizedAccount.selector,
                stranger,
                registry.ESCROW_ROLE()
            )
        );

        vm.prank(stranger);

        registry.recordOutcome(
            1, alice, bob,
            IReputationRegistry.Outcome.Completed
        );
    }

    function test_DuplicateOutcomeRejected() public {
        _record(1, IReputationRegistry.Outcome.Completed);

        vm.expectRevert(
            ReputationRegistry.OutcomeAlreadyRecorded.selector
        );

        _record(1, IReputationRegistry.Outcome.Completed);
    }

    function test_SameParticipantsRejected() public {
        vm.expectRevert(
            ReputationRegistry.InvalidParticipants.selector
        );

        vm.prank(escrow);

        registry.recordOutcome(
            1, alice, alice,
            IReputationRegistry.Outcome.Completed
        );
    }

    function test_UnregisteredCustomerRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                ReputationRegistry.NotRegistered.selector,
                stranger
            )
        );

        vm.prank(escrow);

        registry.recordOutcome(
            1, stranger, bob,
            IReputationRegistry.Outcome.Completed
        );
    }

    function test_UnregisteredProviderRejected() public {
        vm.expectRevert(
            abi.encodeWithSelector(
                ReputationRegistry.NotRegistered.selector,
                stranger
            )
        );

        vm.prank(escrow);

        registry.recordOutcome(
            1, alice, stranger,
            IReputationRegistry.Outcome.Completed
        );
    }

    function test_Pagination() public view {
        address[] memory page = registry.getUsers(0, 1);

        assertEq(page.length, 1);
        assertEq(page[0], alice);

        page = registry.getUsers(1, 10);

        assertEq(page.length, 1);
        assertEq(page[0], bob);
    }

    function test_EmptyPage() public view {
        address[] memory page = registry.getUsers(2, 10);
        assertEq(page.length, 0);
    }

    function test_ZeroPageSizeRejected() public {
        vm.expectRevert(
            ReputationRegistry.InvalidPageSize.selector
        );

        registry.getUsers(0, 0);
    }

    function test_OversizedPageRejected() public {
        vm.expectRevert(
            ReputationRegistry.InvalidPageSize.selector
        );

        registry.getUsers(0, 101);
    }
}
