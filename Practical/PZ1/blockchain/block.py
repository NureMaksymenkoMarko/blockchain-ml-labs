
import hashlib
import time
from dataclasses import dataclass, field

from blockchain.merkle import merkle_root
from blockchain.transaction import Transaction, canonical_json


@dataclass
class Block:
    index: int
    previous_hash: str
    transactions: list[Transaction]
    difficulty: int
    timestamp: int = field(default_factory=lambda: time.time_ns())
    nonce: int = 0

    @property
    def merkle_root(self) -> str:
        return merkle_root([tx.txid for tx in self.transactions])

    def header(self) -> dict:
        """Return the deterministic block header."""
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "merkle_root": self.merkle_root,
            "difficulty": self.difficulty,
            "nonce": self.nonce,
        }

    @property
    def hash(self) -> str:
        """Calculate SHA-256 of the block header."""
        return hashlib.sha256(canonical_json(self.header())).hexdigest()

    def has_valid_pow(self) -> bool:
        if not isinstance(self.difficulty, int):
            return False
        if self.difficulty < 0 or self.difficulty > 64:
            return False
        return self.hash.startswith("0" * self.difficulty)

    def mine(self) -> tuple[str, int]:
        """Find a nonce satisfying the current PoW difficulty."""
        if not isinstance(self.difficulty, int) or not (0 <= self.difficulty <= 64):
            raise ValueError("Invalid mining difficulty")

        self.nonce = 0
        attempts = 0

        while True:
            attempts += 1
            block_hash = self.hash

            if block_hash.startswith("0" * self.difficulty):
                return block_hash, attempts

            self.nonce += 1
