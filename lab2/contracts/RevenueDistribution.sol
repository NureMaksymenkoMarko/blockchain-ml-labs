// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
/// @title Pull-based distribution of test ETH.
contract RevenueDistribution is ReentrancyGuard {
    error Unauthorized();
    error ZeroAddress();
    error AlreadyBound();
    error InvalidShares();
    error ZeroAmount();
    error NoClaim();
    error TransferFailed();
    address public immutable admin;
    address public billing;
    address[] private providers;
    uint16[] private shares;
    mapping(address => uint256) public claimable;
    uint256 public totalClaimable;
    event BillingBound(address indexed billing);
    event SharesChanged(address[] providers, uint16[] bps);
    event Allocated(uint256 amount);
    event Claimed(address indexed provider, uint256 amount);
    modifier onlyAdmin() {
        if (msg.sender != admin) revert Unauthorized();
        _;
    }
    /// @notice Initialize the bounded list of providers.
    constructor(address admin_, address[] memory p, uint16[] memory b) {
        if (admin_ == address(0)) revert ZeroAddress();
        admin = admin_;
        _set(p, b);
    }
    /// @notice Bind billing once; no other payer may allocate.
    function bindBilling(address value) external onlyAdmin {
        if (billing != address(0)) revert AlreadyBound();
        if (value == address(0) || value.code.length == 0) revert ZeroAddress();
        billing = value;
        emit BillingBound(value);
    }
    /// @notice Return provider and BPS lists.
    function getShares()
        external
        view
        returns (address[] memory, uint16[] memory)
    {
        return (providers, shares);
    }
    /// @notice Change shares prospectively, preserving accrued claims.
    function setShares(
        address[] calldata p,
        uint16[] calldata b
    ) external onlyAdmin {
        _set(p, b);
    }
    function _set(address[] memory p, uint16[] memory b) internal {
        if (p.length == 0 || p.length > 10 || p.length != b.length)
            revert InvalidShares();
        uint256 sum = 0;
        for (uint256 i; i < p.length; ++i) {
            if (p[i] == address(0) || b[i] == 0) revert InvalidShares();
            for (uint256 j; j < i; ++j)
                if (p[i] == p[j]) revert InvalidShares();
            sum += b[i];
        }
        if (sum != 10000) revert InvalidShares();
        providers = p;
        shares = b;
        emit SharesChanged(p, b);
    }
    /// @notice Accrue revenue to each provider; last receives rounding remainder.
    function allocate() external payable {
        if (msg.sender != billing) revert Unauthorized();
        if (msg.value == 0) revert ZeroAmount();
        uint256 amount = msg.value;
        uint256 remaining = amount;
        uint256 n = providers.length;
        for (uint256 i; i < n; ++i) {
            uint256 value = i == n - 1
                ? remaining
                : (amount * shares[i]) / 10000;
            remaining -= value;
            claimable[providers[i]] += value;
        }
        totalClaimable += amount;
        emit Allocated(amount);
    }
    /// @notice Withdraw accrued revenue; effects precede interaction.
    function claim() external nonReentrant {
        uint256 amount = claimable[msg.sender];
        if (amount == 0) revert NoClaim();
        claimable[msg.sender] = 0;
        totalClaimable -= amount;
        (bool ok, ) = payable(msg.sender).call{value: amount}("");
        if (!ok) revert TransferFailed();
        emit Claimed(msg.sender, amount);
    }
}
