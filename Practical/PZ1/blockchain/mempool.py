
from collections.abc import Callable

from blockchain.transaction import Transaction


class Mempool:
    """Pool of validated, unconfirmed transactions."""

    def __init__(
        self,
        get_balance: Callable[[str], int],
        get_nonce: Callable[[str], int],
        is_confirmed: Callable[[str], bool],
    ):
        self.get_balance = get_balance
        self.get_nonce = get_nonce
        self.is_confirmed = is_confirmed
        self.pending: dict[str, Transaction] = {}

    def add(self, tx: Transaction) -> str:
        """Validate and add a transaction to the mempool."""

        # 1. Verify digital signature and transaction structure.
        if not tx.verify():
            raise ValueError("INVALID_SIGNATURE_OR_TRANSACTION")

        txid = tx.txid

        # 2. Reject duplicate or already confirmed transactions.
        if txid in self.pending or self.is_confirmed(txid):
            raise ValueError("DUPLICATE_TRANSACTION")

        sender_pending = [
            item
            for item in self.pending.values()
            if item.sender == tx.sender
        ]

        # 3. Check sender nonce, including pending transactions.
        expected_nonce = self.get_nonce(tx.sender) + len(sender_pending)

        if tx.nonce != expected_nonce:
            raise ValueError("INVALID_NONCE")

        # 4. Reserve balances for transactions already pending.
        reserved = sum(
            item.amount + item.fee
            for item in sender_pending
        )

        available_balance = self.get_balance(tx.sender) - reserved
        required_balance = tx.amount + tx.fee

        if required_balance > available_balance:
            raise ValueError("INSUFFICIENT_BALANCE")

        self.pending[txid] = tx
        return txid

    def remove(self, txids: list[str]) -> None:
        """Remove transactions included in a confirmed block."""
        for txid in txids:
            self.pending.pop(txid, None)

    def clear(self) -> None:
        """Clear all pending transactions."""
        self.pending.clear()

    def get_transactions(self) -> list[Transaction]:
        """Return currently pending transactions."""
        return list(self.pending.values())

    def __len__(self) -> int:
        return len(self.pending)
