
import pytest

from blockchain.transaction import Transaction, canonical_json
from blockchain.wallet import Wallet


def make_transaction():
    """Create a valid signed transaction for testing."""
    alice = Wallet.generate()
    bob = Wallet.generate()

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=100,
        fee=2,
        nonce=0,
    )

    tx.sign(alice)
    return alice, bob, tx


def test_valid_signed_transaction():
    """A correctly signed transaction must pass verification."""
    _, _, tx = make_transaction()

    assert tx.verify()


def test_modified_amount_rejected():
    """Changing the amount invalidates the signature."""
    _, _, tx = make_transaction()

    tx.amount = 1000

    assert not tx.verify()


def test_modified_recipient_rejected():
    """Changing the recipient invalidates the signature."""
    _, _, tx = make_transaction()

    tx.recipient = Wallet.generate().address

    assert not tx.verify()


def test_modified_nonce_rejected():
    """Changing the nonce invalidates the signature."""
    _, _, tx = make_transaction()

    tx.nonce = 1

    assert not tx.verify()


def test_wrong_wallet_cannot_sign():
    """A wallet cannot sign a transaction for another sender."""
    alice = Wallet.generate()
    bob = Wallet.generate()

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=10,
        fee=1,
        nonce=0,
    )

    with pytest.raises(ValueError):
        tx.sign(bob)


def test_negative_amount_rejected():
    """Transactions with negative amounts must be rejected."""
    _, _, tx = make_transaction()

    tx.amount = -1

    assert not tx.verify()


def test_negative_fee_rejected():
    """Transactions with negative fees must be rejected."""
    _, _, tx = make_transaction()

    tx.fee = -1

    assert not tx.verify()


def test_canonical_json_independent_of_key_order():
    """JSON serialization must not depend on dictionary key order."""
    first = canonical_json({
        "amount": 10,
        "nonce": 2,
    })

    second = canonical_json({
        "nonce": 2,
        "amount": 10,
    })

    assert first == second


def test_transaction_id_is_deterministic():
    """A transaction must have a stable SHA-256 identifier."""
    _, _, tx = make_transaction()

    first_id = tx.txid
    second_id = tx.txid

    assert first_id == second_id
    assert len(first_id) == 64


def test_signature_replay_with_changed_fee_rejected():
    """Changing the fee must invalidate the existing signature."""
    _, _, tx = make_transaction()

    tx.fee = 20

    assert not tx.verify()
