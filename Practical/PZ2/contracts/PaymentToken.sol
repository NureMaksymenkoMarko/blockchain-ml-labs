// SPDX-License-Identifier: MIT
pragma solidity ^0.8.39;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";

/// @title PaymentToken
/// @notice Платіжний токен системи Escrow.
contract PaymentToken is ERC20, AccessControl {
    /// @notice Роль для випуску токенів.
    bytes32 public constant MINTER_ROLE =
        keccak256("MINTER_ROLE");

    error InvalidAddress();
    error InvalidAmount();

    /// @notice Ініціалізує токен і призначає адміністратора.
    /// @param admin Адреса адміністратора.
    constructor(address admin)
        ERC20("Escrow Payment Token", "EPT")
    {
        if (admin == address(0)) {
            revert InvalidAddress();
        }

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(MINTER_ROLE, admin);
    }

    /// @notice Випускає нові платіжні токени.
    /// @param recipient Адреса отримувача.
    /// @param amount Кількість токенів у мінімальних одиницях.
    function mint(
        address recipient,
        uint256 amount
    ) external onlyRole(MINTER_ROLE) {
        if (recipient == address(0)) {
            revert InvalidAddress();
        }

        if (amount == 0) {
            revert InvalidAmount();
        }

        _mint(recipient, amount);
    }
}
