
import pytest

from blockchain.chain import Blockchain
from blockchain.consensus import adopt_chain, cumulative_work
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def test_cumulative_work():
    chain = Blockchain(difficulty=1)
    miner = Wallet.generate()

    assert cumulative_work(chain.chain) == 0

    chain.mine_pending(miner.address)

    assert cumulative_work(chain.chain) == 16


def test_longer_valid_chain_adopted():
    local = Blockchain(difficulty=1)
    remote = Blockchain(difficulty=1)
    miner = Wallet.generate()

    local.mine_pending(miner.address)

    remote.mine_pending(miner.address)
    remote.mine_pending(miner.address)

    result = adopt_chain(local, remote.chain)

    assert result is True
    assert len(local.chain) == 3
    assert local.chain[-1].hash == remote.chain[-1].hash
    assert local.validate_chain()


def test_shorter_chain_rejected():
    local = Blockchain(difficulty=1)
    remote = Blockchain(difficulty=1)
    miner = Wallet.generate()

    local.mine_pending(miner.address)
    local.mine_pending(miner.address)

    remote.mine_pending(miner.address)

    result = adopt_chain(local, remote.chain)

    assert result is False
    assert len(local.chain) == 3


def test_equal_work_does_not_replace_chain():
    local = Blockchain(difficulty=1)
    remote = Blockchain(difficulty=1)

    local.mine_pending(Wallet.generate().address)
    remote.mine_pending(Wallet.generate().address)

    original_tip = local.chain[-1].hash

    assert adopt_chain(local, remote.chain) is False
    assert local.chain[-1].hash == original_tip


def test_invalid_chain_rejected():
    local = Blockchain(difficulty=1)
    remote = Blockchain(difficulty=1)
    miner = Wallet.generate()

    remote.mine_pending(miner.address)
    remote.chain[1].transactions[0].amount = 9999

    with pytest.raises(ValueError):
        adopt_chain(local, remote.chain)

    assert len(local.chain) == 1
    assert local.validate_chain()


def test_orphaned_transaction_returns_to_mempool():
    local = Blockchain(difficulty=1)
    remote = Blockchain(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()

    # Fund Alice on both competing branches.
    local.mine_pending(alice.address)
    remote.mine_pending(alice.address)

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=10,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    # Confirm the transaction on the local branch.
    local.add_transaction(tx)
    local.mine_pending(alice.address)

    # The remote branch eventually becomes stronger.
    remote.mine_pending(alice.address)
    remote.mine_pending(alice.address)

    assert adopt_chain(local, remote.chain) is True

    # The orphaned transaction should return to the mempool.
    assert not local.is_confirmed(tx.txid)
    assert tx.txid in local.mempool.pending

    # Confirm it again on the winning chain.
    local.mine_pending(alice.address)

    assert local.is_confirmed(tx.txid)
    assert local.get_balance(bob.address) == 10
    assert local.validate_chain()
