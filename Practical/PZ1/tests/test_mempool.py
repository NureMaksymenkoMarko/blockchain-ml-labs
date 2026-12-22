
import pytest

from blockchain.mempool import Mempool
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


@pytest.fixture
def setup_mempool():
    alice = Wallet.generate()
    bob = Wallet.generate()

    balances = {
        alice.address: 100,
        bob.address: 0,
    }

    nonces = {
        alice.address: 0,
        bob.address: 0,
    }

    confirmed = set()

    pool = Mempool(
        get_balance=lambda address: balances.get(address, 0),
        get_nonce=lambda address: nonces.get(address, 0),
        is_confirmed=lambda txid: txid in confirmed,
    )

    return alice, bob, pool, balances, confirmed


def create_transaction(alice, bob, amount=10, fee=1, nonce=0):
    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=amount,
        fee=fee,
        nonce=nonce,
    )
    tx.sign(alice)
    return tx


def test_valid_transaction_added(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob)

    assert pool.add(tx) == tx.txid
    assert len(pool) == 1


def test_invalid_signature_rejected(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob)
    tx.amount = 999

    with pytest.raises(ValueError, match="INVALID_SIGNATURE"):
        pool.add(tx)


def test_insufficient_balance_rejected(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob, amount=200)

    with pytest.raises(ValueError, match="INSUFFICIENT_BALANCE"):
        pool.add(tx)


def test_invalid_nonce_rejected(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob, nonce=5)

    with pytest.raises(ValueError, match="INVALID_NONCE"):
        pool.add(tx)


def test_duplicate_transaction_rejected(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob)
    pool.add(tx)

    with pytest.raises(ValueError, match="DUPLICATE_TRANSACTION"):
        pool.add(tx)


def test_confirmed_transaction_rejected(setup_mempool):
    alice, bob, pool, _, confirmed = setup_mempool

    tx = create_transaction(alice, bob)
    confirmed.add(tx.txid)

    with pytest.raises(ValueError, match="DUPLICATE_TRANSACTION"):
        pool.add(tx)


def test_double_spending_rejected(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    first = create_transaction(
        alice, bob, amount=80, fee=1, nonce=0
    )

    second = create_transaction(
        alice, bob, amount=80, fee=1, nonce=1
    )

    pool.add(first)

    with pytest.raises(ValueError, match="INSUFFICIENT_BALANCE"):
        pool.add(second)


def test_sequential_nonces_allowed(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    first = create_transaction(
        alice, bob, amount=10, nonce=0
    )

    second = create_transaction(
        alice, bob, amount=10, nonce=1
    )

    pool.add(first)
    pool.add(second)

    assert len(pool) == 2


def test_remove_confirmed_transactions(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob)
    pool.add(tx)

    pool.remove([tx.txid])

    assert len(pool) == 0


def test_clear_mempool(setup_mempool):
    alice, bob, pool, _, _ = setup_mempool

    tx = create_transaction(alice, bob)
    pool.add(tx)

    pool.clear()

    assert len(pool) == 0
