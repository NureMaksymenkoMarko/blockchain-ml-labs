
import pytest

from blockchain.chain import Blockchain
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def test_genesis_block():
    chain = Blockchain()

    assert len(chain.chain) == 1
    assert chain.chain[0].index == 0
    assert chain.validate_chain()


def test_genesis_identical_between_nodes():
    first = Blockchain()
    second = Blockchain()

    assert first.chain[0].hash == second.chain[0].hash


def test_mining_reward():
    chain = Blockchain(difficulty=1)
    miner = Wallet.generate()

    block = chain.mine_pending(miner.address)

    assert block.has_valid_pow()
    assert chain.get_balance(miner.address) == 50
    assert chain.validate_chain()


def test_transfer_and_mining_fee():
    chain = Blockchain(difficulty=1)
    alice = Wallet.generate()
    bob = Wallet.generate()
    miner = Wallet.generate()

    chain.mine_pending(alice.address)

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=20,
        fee=2,
        nonce=0,
    )
    tx.sign(alice)

    chain.add_transaction(tx)
    chain.mine_pending(miner.address)

    assert chain.get_balance(alice.address) == 28
    assert chain.get_balance(bob.address) == 20
    assert chain.get_balance(miner.address) == 52
    assert chain.get_nonce(alice.address) == 1
    assert chain.is_confirmed(tx.txid)
    assert chain.validate_chain()


def test_overspending_rejected():
    chain = Blockchain()
    alice = Wallet.generate()
    bob = Wallet.generate()

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=100,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    with pytest.raises(ValueError, match="INSUFFICIENT_BALANCE"):
        chain.add_transaction(tx)


def test_old_transaction_tampering_detected():
    chain = Blockchain()
    alice = Wallet.generate()
    bob = Wallet.generate()

    chain.mine_pending(alice.address)

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=10,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    chain.add_transaction(tx)
    chain.mine_pending(alice.address)

    assert chain.validate_chain()

    # Simulate unauthorized modification of a confirmed block.
    chain.chain[2].transactions[1].amount = 100

    assert not chain.validate_chain()


def test_mining_removes_confirmed_transactions():
    chain = Blockchain()
    alice = Wallet.generate()
    bob = Wallet.generate()

    chain.mine_pending(alice.address)

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=5,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    chain.add_transaction(tx)
    assert len(chain.mempool) == 1

    chain.mine_pending(alice.address)

    assert len(chain.mempool) == 0
    assert chain.validate_chain()


def test_forged_mining_reward_rejected():
    chain = Blockchain()
    miner = Wallet.generate()

    block = chain.mine_pending(miner.address)
    assert chain.validate_chain()

    # A miner attempts to increase their own reward.
    block.transactions[0].amount = 5000

    assert not chain.validate_chain()
