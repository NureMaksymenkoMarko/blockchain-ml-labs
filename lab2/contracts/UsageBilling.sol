// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {DynamicPricing} from "./DynamicPricing.sol";
import {RevenueDistribution} from "./RevenueDistribution.sol";
/// @title Prepaid usage billing with dual-signed, replay-protected receipts.
contract UsageBilling is EIP712, ReentrancyGuard {
    error Unauthorized();
    error ZeroAddress();
    error ZeroAmount();
    error Paused();
    error BadLength();
    error InvalidSignature();
    error Replay();
    error Expired();
    error BadEpoch();
    error PriceExceeded();
    error InsufficientBalance();
    error PendingWithdrawal();
    error NotReady();
    error TransferFailed();
    error InvalidState();
    error InvalidReceipt();
    bytes32 public constant RECEIPT_TYPEHASH =
        keccak256(
            "Receipt(bytes32 id,address client,uint64 epoch,uint32 units,uint256 maxCharge,uint64 validUntil,uint64 issuedAt,uint64 signerEpoch,bytes32 resultHash)"
        );
    address public immutable admin;
    DynamicPricing public immutable pricing;
    RevenueDistribution public immutable revenue;
    bool public paused;
    uint64 public signerEpoch = 1;
    uint256 public totalBalances;
    mapping(address => bool) public relayers;
    mapping(address => bool) public serviceSigners;
    mapping(address => uint256) public balances;
    enum State {
        None,
        Registered,
        Settled,
        Expired
    }
    struct Receipt {
        bytes32 id;
        address client;
        uint64 epoch;
        uint32 units;
        uint256 maxCharge;
        uint64 validUntil;
        uint64 issuedAt;
        uint64 signerEpoch;
        bytes32 resultHash;
    }
    struct Stored {
        bytes32 digest;
        uint64 validUntil;
        State state;
    }
    struct Withdrawal {
        uint256 amount;
        uint64 requestedAt;
        uint64 readyAt;
    }
    mapping(bytes32 => Stored) public receipts;
    mapping(address => Withdrawal) public withdrawals;
    event Deposited(address indexed client, uint256 amount);
    event WithdrawalRequested(
        address indexed client,
        uint256 amount,
        uint64 readyAt
    );
    event Withdrawn(address indexed client, uint256 amount);
    event ReceiptRegistered(
        bytes32 indexed id,
        address indexed client,
        bytes32 resultHash
    );
    event ReceiptExpired(bytes32 indexed id);
    event Settled(
        bytes32 indexed id,
        address indexed client,
        uint256 charge,
        uint64 epoch
    );
    event SignerChanged(
        address indexed signer,
        bool allowed,
        uint64 signerEpoch
    );
    event RelayerChanged(address indexed relayer, bool allowed);
    event BillingPaused(bool paused);
    modifier onlyAdmin() {
        if (msg.sender != admin) revert Unauthorized();
        _;
    }
    modifier onlyRelayer() {
        if (!relayers[msg.sender]) revert Unauthorized();
        _;
    }
    modifier active() {
        if (paused) revert Paused();
        _;
    }
    /// @notice Wire fixed dependencies and administrator.
    constructor(
        address admin_,
        DynamicPricing pricing_,
        RevenueDistribution revenue_
    ) EIP712("MLPayBilling", "1") {
        if (
            admin_ == address(0) ||
            address(pricing_).code.length == 0 ||
            address(revenue_).code.length == 0
        ) revert ZeroAddress();
        admin = admin_;
        pricing = pricing_;
        revenue = revenue_;
    }
    /// @notice Enable or disable an authorised settlement account.
    function setRelayer(address relayer, bool value) external onlyAdmin {
        if (relayer == address(0)) revert ZeroAddress();
        relayers[relayer] = value;
        emit RelayerChanged(relayer, value);
    }
    /// @notice Modify service signer; invalidate outstanding old-epoch signatures.
    function setSigner(address signer, bool value) external onlyAdmin {
        if (signer == address(0)) revert ZeroAddress();
        serviceSigners[signer] = value;
        ++signerEpoch;
        emit SignerChanged(signer, value, signerEpoch);
    }
    /// @notice Halt new deposits, registration and settlement, not delayed refunds.
    function pause(bool value) external onlyAdmin {
        paused = value;
        emit BillingPaused(value);
    }
    /// @notice Deposit test ETH into caller's prepaid balance.
    function deposit() external payable active {
        if (msg.value == 0) revert ZeroAmount();
        balances[msg.sender] += msg.value;
        totalBalances += msg.value;
        emit Deposited(msg.sender, msg.value);
    }
    /// @notice Request withdrawal, allowing previously issued receipts to settle.
    function requestWithdraw(uint256 amount) external {
        if (amount == 0) revert ZeroAmount();
        if (withdrawals[msg.sender].readyAt != 0) revert PendingWithdrawal();
        if (amount > balances[msg.sender]) revert InsufficientBalance();
        uint64 ready = uint64(block.timestamp + 2 hours);
        withdrawals[msg.sender] = Withdrawal(
            amount,
            uint64(block.timestamp),
            ready
        );
        emit WithdrawalRequested(msg.sender, amount, ready);
    }
    /// @notice Withdraw min(requested,remaining balance) after two hours.
    function withdraw() external nonReentrant {
        Withdrawal memory w = withdrawals[msg.sender];
        if (w.readyAt == 0 || block.timestamp < w.readyAt) revert NotReady();
        uint256 amount = w.amount < balances[msg.sender]
            ? w.amount
            : balances[msg.sender];
        delete withdrawals[msg.sender];
        balances[msg.sender] -= amount;
        totalBalances -= amount;
        if (amount != 0) {
            (bool ok, ) = payable(msg.sender).call{value: amount}("");
            if (!ok) revert TransferFailed();
        }
        emit Withdrawn(msg.sender, amount);
    }
    /// @notice Whether an identifier is permanently unavailable.
    function used(bytes32 id) external view returns (bool) {
        return
            receipts[id].state == State.Settled ||
            receipts[id].state == State.Expired;
    }
    /// @notice Compute the EIP-712 digest of a receipt.
    function receiptDigest(Receipt calldata r) public view returns (bytes32) {
        return
            _hashTypedDataV4(
                keccak256(
                    abi.encode(
                        RECEIPT_TYPEHASH,
                        r.id,
                        r.client,
                        r.epoch,
                        r.units,
                        r.maxCharge,
                        r.validUntil,
                        r.issuedAt,
                        r.signerEpoch,
                        r.resultHash
                    )
                )
            );
    }
    function _validate(
        Receipt calldata r,
        bytes calldata cs,
        bytes calldata ss
    ) internal view returns (bytes32 digest) {
        if (
            r.id == bytes32(0) ||
            r.client == address(0) ||
            r.units == 0 ||
            r.maxCharge == 0 ||
            r.resultHash == bytes32(0)
        ) revert InvalidReceipt();
        if (block.timestamp > r.validUntil) revert Expired();
        if (
            r.issuedAt > block.timestamp ||
            r.epoch != r.issuedAt / 3600 ||
            r.validUntil < r.issuedAt ||
            r.validUntil > (uint256(r.epoch) + 2) * 3600
        ) revert BadEpoch();
        Withdrawal memory w = withdrawals[r.client];
        if (w.readyAt != 0 && r.issuedAt > w.requestedAt)
            revert PendingWithdrawal();
        if (r.signerEpoch != signerEpoch) revert InvalidSignature();
        digest = receiptDigest(r);
        (address c, ECDSA.RecoverError ce, ) = ECDSA.tryRecover(digest, cs);
        (address s, ECDSA.RecoverError se, ) = ECDSA.tryRecover(digest, ss);
        if (
            ce != ECDSA.RecoverError.NoError ||
            se != ECDSA.RecoverError.NoError ||
            c != r.client ||
            !serviceSigners[s]
        ) revert InvalidSignature();
    }
    function _register(Receipt calldata r, bytes32 digest) internal {
        Stored storage entry = receipts[r.id];
        if (entry.state != State.None) revert InvalidState();
        entry.digest = digest;
        entry.validUntil = r.validUntil;
        entry.state = State.Registered;
        emit ReceiptRegistered(r.id, r.client, r.resultHash);
    }
    /// @notice Register a valid signed receipt without debiting; may later settle or expire.
    function registerReceipt(
        Receipt calldata r,
        bytes calldata cs,
        bytes calldata ss
    ) external onlyRelayer active {
        _register(r, _validate(r, cs, ss));
    }
    /// @notice Mark a registered receipt expired after deadline; final state.
    function expireReceipt(bytes32 id) external {
        Stored storage entry = receipts[id];
        if (entry.state != State.Registered) revert InvalidState();
        if (block.timestamp <= entry.validUntil) revert NotReady();
        entry.state = State.Expired;
        emit ReceiptExpired(id);
    }
    /// @notice Settle up to 50 receipts atomically, aggregate revenue once per batch.
    function settleBatch(
        Receipt[] calldata rs,
        bytes[] calldata cs,
        bytes[] calldata ss
    ) external onlyRelayer active nonReentrant {
        uint256 n = rs.length;
        if (n == 0 || n > 50 || cs.length != n || ss.length != n)
            revert BadLength();
        uint256 total = 0;
        for (uint256 i; i < n; ++i) {
            Receipt calldata r = rs[i];
            Stored storage entry = receipts[r.id];
            if (entry.state == State.Settled || entry.state == State.Expired)
                revert Replay();
            bytes32 digest = _validate(r, cs[i], ss[i]);
            if (entry.state == State.Registered && entry.digest != digest) {
                revert InvalidState();
            }
            if (entry.state == State.None) {
                _register(r, digest);
            }
            uint256 charge = pricing.quote(r.client, r.epoch, r.units);
            if (charge > r.maxCharge) revert PriceExceeded();
            if (charge > balances[r.client]) revert InsufficientBalance();
            entry.state = State.Settled;
            balances[r.client] -= charge;
            total += charge;
            pricing.record(r.client, r.units);
            emit Settled(r.id, r.client, charge, r.epoch);
        }
        totalBalances -= total;
        revenue.allocate{value: total}();
    }
}
