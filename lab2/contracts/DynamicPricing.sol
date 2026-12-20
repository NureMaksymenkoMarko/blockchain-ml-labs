// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {EIP712} from "@openzeppelin/contracts/utils/cryptography/EIP712.sol";
import {ECDSA} from "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";

/// @title Hourly tariff checkpoints and bounded oracle decisions.
contract DynamicPricing is EIP712 {
    error Unauthorized();
    error ZeroAddress();
    error AlreadyBound();
    error BadEpoch();
    error OutOfRange();
    error StepTooLarge();
    error DuplicateEpoch();
    error BadEvidence();
    error InvalidSignature();
    error Paused();
    error ZeroUnits();
    uint256 public constant MIN_PRICE = 5e11;
    uint256 public constant MAX_PRICE = 2e12;
    uint256 public constant START_PRICE = 1e12;
    bytes32 public constant DECISION_TYPEHASH =
        keccak256(
            "Decision(uint64 epoch,uint256 price,uint256 demand,bytes32 modelVersion,bytes32 inputHash,uint64 oracleEpoch)"
        );
    address public immutable admin;
    address public oracle;
    address public attestor;
    address public billing;
    uint64 public oracleEpoch = 1;
    bool public paused;
    struct Checkpoint {
        uint64 epoch;
        uint192 price;
    }
    struct Decision {
        uint256 price;
        uint256 demand;
        bytes32 modelVersion;
        bytes32 inputHash;
        uint64 oracleEpoch;
    }
    struct Loyalty {
        uint64 firstSettled;
        uint64 units;
    }
    Checkpoint[] private checkpoints;
    mapping(uint64 => Decision) public decisions;
    mapping(address => Loyalty) public loyalty;
    event BillingBound(address indexed billing);
    event OracleChanged(
        address indexed oracle,
        address indexed attestor,
        uint64 oracleEpoch
    );
    event PricingPaused(bool paused);
    event PriceUpdated(
        uint64 indexed epoch,
        uint256 price,
        uint256 demand,
        bytes32 modelVersion,
        bytes32 inputHash,
        uint64 oracleEpoch
    );
    event UsageRecorded(address indexed client, uint32 units, uint64 total);
    modifier onlyAdmin() {
        if (msg.sender != admin) revert Unauthorized();
        _;
    }
    /// @notice Initialize roles and starting tariff.
    constructor(
        address admin_,
        address oracle_,
        address attestor_
    ) EIP712("MLPayPricing", "1") {
        if (
            admin_ == address(0) ||
            oracle_ == address(0) ||
            attestor_ == address(0)
        ) revert ZeroAddress();
        admin = admin_;
        oracle = oracle_;
        attestor = attestor_;
        checkpoints.push(Checkpoint(0, uint192(START_PRICE)));
    }
    /// @notice Bind the only billing contract once.
    function bindBilling(address value) external onlyAdmin {
        if (billing != address(0)) revert AlreadyBound();
        if (value == address(0) || value.code.length == 0) revert ZeroAddress();
        billing = value;
        emit BillingBound(value);
    }
    /// @notice Rotate submitting oracle and independent signing attestor.
    function setOracle(address value, address signer) external onlyAdmin {
        if (value == address(0) || signer == address(0)) revert ZeroAddress();
        oracle = value;
        attestor = signer;
        ++oracleEpoch;
        emit OracleChanged(value, signer, oracleEpoch);
    }
    /// @notice Pause or resume new tariff proposals.
    function pause(bool value) external onlyAdmin {
        paused = value;
        emit PricingPaused(value);
    }
    /// @notice Return the current hourly epoch.
    function currentEpoch() public view returns (uint64) {
        return uint64(block.timestamp / 3600);
    }
    /// @notice Find the last effective tariff using binary search.
    function priceAt(uint64 epoch) public view returns (uint256) {
        uint256 lo = 0;
        uint256 hi = checkpoints.length;
        while (lo + 1 < hi) {
            uint256 m = (lo + hi) / 2;
            if (checkpoints[m].epoch <= epoch) lo = m;
            else hi = m;
        }
        return checkpoints[lo].price;
    }
    /// @notice Submit signed model evidence for the next epoch only.
    function proposePrice(
        uint64 epoch,
        uint256 price,
        uint256 demand,
        bytes32 modelVersion,
        bytes32 inputHash,
        bytes calldata signature
    ) external {
        if (msg.sender != oracle) revert Unauthorized();
        if (paused) revert Paused();
        if (epoch != currentEpoch() + 1) revert BadEpoch();
        if (decisions[epoch].price != 0) revert DuplicateEpoch();
        if (price < MIN_PRICE || price > MAX_PRICE) revert OutOfRange();
        uint256 old = priceAt(currentEpoch());
        if (price * 100 > old * 110 || price * 100 < old * 90)
            revert StepTooLarge();
        if (modelVersion == bytes32(0) || inputHash == bytes32(0))
            revert BadEvidence();
        bytes32 digest = _hashTypedDataV4(
            keccak256(
                abi.encode(
                    DECISION_TYPEHASH,
                    epoch,
                    price,
                    demand,
                    modelVersion,
                    inputHash,
                    oracleEpoch
                )
            )
        );
        (address signer, ECDSA.RecoverError err, ) = ECDSA.tryRecover(
            digest,
            signature
        );
        if (err != ECDSA.RecoverError.NoError || signer != attestor)
            revert InvalidSignature();
        decisions[epoch] = Decision(
            price,
            demand,
            modelVersion,
            inputHash,
            oracleEpoch
        );
        checkpoints.push(Checkpoint(epoch, uint192(price)));
        emit PriceUpdated(
            epoch,
            price,
            demand,
            modelVersion,
            inputHash,
            oracleEpoch
        );
    }
    /// @notice Discount at settlement, no more than ten percent.
    function discountBps(address client) public view returns (uint256) {
        Loyalty memory l = loyalty[client];
        uint256 d = l.units >= 100 ? 500 : 0;
        if (
            l.firstSettled != 0 &&
            block.timestamp >= uint256(l.firstSettled) + 30 days
        ) d += 500;
        return d;
    }
    /// @notice Quote historical price with current loyalty discount.
    function quote(
        address client,
        uint64 epoch,
        uint32 units
    ) external view returns (uint256) {
        if (units == 0) revert ZeroUnits();
        if (epoch > currentEpoch() + 1) revert BadEpoch();
        return (priceAt(epoch) * units * (10000 - discountBps(client))) / 10000;
    }
    /// @notice Record usage only from billing after a successful debit.
    function record(address client, uint32 units) external {
        if (msg.sender != billing) revert Unauthorized();
        if (units == 0) revert ZeroUnits();
        Loyalty storage l = loyalty[client];
        if (l.firstSettled == 0) l.firstSettled = uint64(block.timestamp);
        l.units += units;
        emit UsageRecorded(client, units, l.units);
    }
}
