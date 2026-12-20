// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
interface IBilling {
    function deposit() external payable;
    function requestWithdraw(uint256 amount) external;
    function withdraw() external;
}
interface IRevenue {
    function allocate() external payable;
    function claim() external;
}
/// @notice Test-only contract that rejects all incoming Ether.
contract RejectEther {
    function fund(IBilling b) external payable {b.deposit{value:msg.value}();}
    function request(IBilling b,uint256 amount) external {b.requestWithdraw(amount);}
    function refund(IBilling b) external {b.withdraw();}
    function payout(IRevenue r) external {r.claim();}
    function allocateTo(IRevenue r) external payable {r.allocate{value:msg.value}();}
    receive() external payable {revert("reject");}
}
