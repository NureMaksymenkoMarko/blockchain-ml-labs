// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
/// @notice Isolated storage layout comparison, not a production contract.
contract WideCheckpointBench {
    struct Point {
        uint256 epoch;
        uint256 price;
    }
    Point[] private points;
    /// @notice Append a checkpoint with two storage slots.
    function append(uint64 epoch, uint192 price) external {
        points.push(Point(epoch, price));
    }
    /// @notice Return checkpoint values.
    function get(uint256 i) external view returns (uint256, uint256) {
        return (points[i].epoch, points[i].price);
    }
}
/// @notice Isolated storage layout matching DynamicPricing's packed checkpoint.
contract PackedCheckpointBench {
    struct Point {
        uint64 epoch;
        uint192 price;
    }
    Point[] private points;
    /// @notice Append checkpoint in one storage slot.
    function append(uint64 epoch, uint192 price) external {
        points.push(Point(epoch, price));
    }
    /// @notice Return checkpoint values.
    function get(uint256 i) external view returns (uint256, uint256) {
        return (points[i].epoch, points[i].price);
    }
}
