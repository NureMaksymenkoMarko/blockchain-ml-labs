
import hashlib
import json
from dataclasses import dataclass
from typing import Any

from blockchain.wallet import Wallet, address_from_public_key, verify_signature


def canonical_json(data: dict[str, Any]) -> bytes:
    """Deterministic JSON serialization."""
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


@dataclass
class Transaction:
    sender: str
    recipient: str
    amount: int
    fee: int
    nonce: int
    public_key: str = ""
    signature: str = ""

    def payload(self) -> dict[str, Any]:
        """Fields protected by the digital signature."""
        return {
            "sender": self.sender,
            "recipient": self.recipient,
            "amount": self.amount,
            "fee": self.fee,
            "nonce": self.nonce,
        }

    def signing_bytes(self) -> bytes:
        return canonical_json(self.payload())

    def sign(self, wallet: Wallet) -> None:
        if wallet.address != self.sender:
            raise ValueError("Wallet does not belong to sender")

        self.public_key = wallet.public_key_hex
        self.signature = wallet.sign(self.signing_bytes())

    def verify(self) -> bool:
        """Check structure, address ownership, and signature."""
        if not isinstance(self.amount, int) or isinstance(self.amount, bool):
            return False
        if not isinstance(self.fee, int) or isinstance(self.fee, bool):
            return False
        if not isinstance(self.nonce, int) or isinstance(self.nonce, bool):
            return False

        if self.amount <= 0 or self.fee < 0 or self.nonce < 0:
            return False

        if len(self.recipient) != 64:
            return False

        try:
            bytes.fromhex(self.recipient)
            public_key_bytes = bytes.fromhex(self.public_key)

            if address_from_public_key(public_key_bytes) != self.sender:
                return False

        except ValueError:
            return False

        return verify_signature(
            self.public_key,
            self.signing_bytes(),
            self.signature,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.payload(),
            "public_key": self.public_key,
            "signature": self.signature,
        }

    @property
    def txid(self) -> str:
        return hashlib.sha256(canonical_json(self.to_dict())).hexdigest()
