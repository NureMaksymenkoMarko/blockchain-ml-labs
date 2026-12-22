// SPDX-License-Identifier: MIT
pragma solidity ^0.8.39;

/// @title IReputationRegistry
/// @notice Інтерфейс реєстру репутації.
interface IReputationRegistry {
    enum Outcome {
        Completed,
        Refunded,
        Resolved
    }

    /// @notice Перевіряє реєстрацію користувача.
    function isRegistered(address account)
        external view returns (bool);

    /// @notice Записує результат завершеної угоди.
    function recordOutcome(
        uint256 dealId,
        address customer,
        address provider,
        Outcome outcome
    ) external;
}
