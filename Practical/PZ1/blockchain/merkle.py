
import hashlib


def sha256(data: bytes) -> bytes:
    """Return SHA-256 digest of input bytes."""
    return hashlib.sha256(data).digest()


def merkle_root(txids: list[str]) -> str:
    """
    Calculate Merkle root from transaction IDs.

    Each transaction ID is a 64-character SHA-256 hex string.
    When a level contains an odd number of hashes,
    the last hash is duplicated.
    """
    if not txids:
        return sha256(b"").hex()

    level = []

    for txid in txids:
        if not isinstance(txid, str) or len(txid) != 64:
            raise ValueError("Invalid transaction ID")

        try:
            leaf = bytes.fromhex(txid)
        except ValueError as exc:
            raise ValueError("Invalid transaction ID") from exc

        level.append(leaf)

    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])

        next_level = []

        for i in range(0, len(level), 2):
            combined = level[i] + level[i + 1]
            parent_hash = sha256(combined)
            next_level.append(parent_hash)

        level = next_level

    return level[0].hex()
