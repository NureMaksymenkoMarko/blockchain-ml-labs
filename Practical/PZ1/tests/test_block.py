
import pytest

from blockchain.block import Block
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def make_block(difficulty=1):
    alice = Wallet.generate()
    bob = Wallet.generate()

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=25,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    return Block(
        index=1,
        previous_hash="0" * 64,
        transactions=[tx],
        difficulty=difficulty,
        timestamp=1700000000000000000,
    )


def test_block_header_contains_required_fields():
    block = make_block()
    header = block.header()

    assert set(header) == {
        "index",
        "timestamp",
        "previous_hash",
        "merkle_root",
        "difficulty",
        "nonce",
    }


def test_block_hash_is_deterministic():
    block = make_block()
    assert block.hash == block.hash
    assert len(block.hash) == 64


def test_mining_produces_valid_proof():
    block = make_block(difficulty=2)
    block_hash, attempts = block.mine()

    assert block_hash.startswith("00")
    assert attempts >= 1
    assert block.has_valid_pow()


def test_changing_transaction_changes_block_hash():
    block = make_block()
    original_hash = block.hash

    block.transactions[0].amount += 1

    assert block.hash != original_hash


def test_changing_previous_hash_changes_block_hash():
    block = make_block()
    original_hash = block.hash

    block.previous_hash = "a" * 64

    assert block.hash != original_hash


def test_invalid_difficulty_rejected():
    block = make_block(difficulty=-1)

    with pytest.raises(ValueError):
        block.mine()


def test_difficulty_zero_mines_immediately():
    block = make_block(difficulty=0)

    _, attempts = block.mine()

    assert attempts == 1
    assert block.has_valid_pow()
