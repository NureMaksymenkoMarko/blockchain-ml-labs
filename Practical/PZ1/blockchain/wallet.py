
import hashlib
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def address_from_public_key(public_key: bytes) -> str:
    """Generate an address from a raw Ed25519 public key."""
    if len(public_key) != 32:
        raise ValueError("Invalid public key length")
    return hashlib.sha256(public_key).hexdigest()


def verify_signature(
    public_key_hex: str,
    message: bytes,
    signature_hex: str,
) -> bool:
    """Verify a signature without accessing the private key."""
    try:
        public_key_bytes = bytes.fromhex(public_key_hex)
        signature_bytes = bytes.fromhex(signature_hex)

        if len(public_key_bytes) != 32 or len(signature_bytes) != 64:
            return False

        public_key = Ed25519PublicKey.from_public_bytes(public_key_bytes)
        public_key.verify(signature_bytes, message)
        return True
    except (ValueError, InvalidSignature):
        return False


@dataclass
class Wallet:
    """Ed25519 wallet with an address derived from the public key."""

    private_key: Ed25519PrivateKey

    @classmethod
    def generate(cls) -> "Wallet":
        return cls(Ed25519PrivateKey.generate())

    @property
    def public_key_bytes(self) -> bytes:
        return self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )

    @property
    def public_key_hex(self) -> str:
        return self.public_key_bytes.hex()

    @property
    def address(self) -> str:
        return address_from_public_key(self.public_key_bytes)

    def sign(self, message: bytes) -> str:
        return self.private_key.sign(message).hex()

    def verify(self, message: bytes, signature_hex: str) -> bool:
        return verify_signature(
            self.public_key_hex,
            message,
            signature_hex,
        )
