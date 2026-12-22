"""Merkle inclusion proofs for the educational light client.

Uses the same leaves and odd-leaf duplication rule as blockchain.merkle.
The proof contains sibling hashes and their positions; verification only
needs a transaction ID, the claimed root, and the proof, not the full block.
"""

from blockchain.merkle import sha256, merkle_root


def create_merkle_proof(txids: list[str], index: int) -> list[dict[str, str]]:
    if not txids or not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(txids):
        raise ValueError("INVALID_PROOF_INDEX")
    # Validate the same encoding rules as the canonical Merkle implementation.
    merkle_root(txids)
    level = [bytes.fromhex(txid) for txid in txids]
    proof: list[dict[str, str]] = []
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        sibling = index ^ 1
        proof.append({
            "hash": level[sibling].hex(),
            "position": "left" if sibling < index else "right",
        })
        level = [sha256(level[i] + level[i+1]) for i in range(0, len(level), 2)]
        index //= 2
    return proof


def verify_merkle_proof(txid: str, root: str, proof: list[dict[str, str]]) -> bool:
    """Verify inclusion against a trusted root from a validated block header."""
    try:
        if not isinstance(txid, str) or len(txid) != 64 or not isinstance(root, str) or len(root) != 64:
            return False
        current = bytes.fromhex(txid)
        expected = bytes.fromhex(root)
        if len(current) != 32 or len(expected) != 32 or not isinstance(proof, list):
            return False
        for step in proof:
            if not isinstance(step, dict) or set(step) != {"hash", "position"}:
                return False
            sibling = bytes.fromhex(step["hash"])
            if len(sibling) != 32:
                return False
            if step["position"] == "left":
                current = sha256(sibling + current)
            elif step["position"] == "right":
                current = sha256(current + sibling)
            else:
                return False
        return current == expected
    except (TypeError, ValueError, KeyError):
        return False
