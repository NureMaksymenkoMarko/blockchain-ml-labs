
import hashlib

import pytest

from blockchain.merkle import merkle_root


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def combine(left: str, right: str) -> str:
    return hashlib.sha256(
        bytes.fromhex(left) + bytes.fromhex(right)
    ).hexdigest()


def test_empty_merkle_tree():
    expected = hashlib.sha256(b"").hexdigest()
    assert merkle_root([]) == expected


def test_single_transaction():
    txid = hash_text("transaction-1")
    assert merkle_root([txid]) == txid


def test_two_transactions():
    a = hash_text("transaction-1")
    b = hash_text("transaction-2")

    assert merkle_root([a, b]) == combine(a, b)


def test_three_transactions_duplicate_last():
    a = hash_text("transaction-1")
    b = hash_text("transaction-2")
    c = hash_text("transaction-3")

    left = combine(a, b)
    right = combine(c, c)

    expected = combine(left, right)

    assert merkle_root([a, b, c]) == expected


def test_four_transactions():
    txids = [hash_text(f"tx-{i}") for i in range(4)]

    left = combine(txids[0], txids[1])
    right = combine(txids[2], txids[3])

    assert merkle_root(txids) == combine(left, right)


def test_changing_transaction_changes_root():
    original = [
        hash_text("Alice sends 10"),
        hash_text("Bob sends 5"),
    ]

    modified = [
        hash_text("Alice sends 100"),
        hash_text("Bob sends 5"),
    ]

    assert merkle_root(original) != merkle_root(modified)


def test_invalid_transaction_id_rejected():
    with pytest.raises(ValueError):
        merkle_root(["not-a-valid-hash"])
