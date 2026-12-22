
import json

import pytest

from blockchain.chain import Blockchain
from blockchain.storage import load_chain, save_chain
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def test_save_and_load_empty_chain(tmp_path):
    path = tmp_path / "chain.json"
    original = Blockchain(difficulty=1)

    save_chain(original, str(path))
    restored = load_chain(str(path))

    assert restored.validate_chain()
    assert len(restored.chain) == 1
    assert restored.chain[0].hash == original.chain[0].hash


def test_restore_mining_reward(tmp_path):
    path = tmp_path / "chain.json"
    miner = Wallet.generate()
    original = Blockchain(difficulty=1)

    original.mine_pending(miner.address)
    save_chain(original, str(path))

    restored = load_chain(str(path))

    assert restored.get_balance(miner.address) == 50
    assert restored.validate_chain()


def test_restore_transactions_and_nonces(tmp_path):
    path = tmp_path / "chain.json"

    alice = Wallet.generate()
    bob = Wallet.generate()
    original = Blockchain(difficulty=1)

    original.mine_pending(alice.address)

    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=20,
        fee=2,
        nonce=0,
    )
    tx.sign(alice)

    original.add_transaction(tx)
    original.mine_pending(alice.address)

    save_chain(original, str(path))
    restored = load_chain(str(path))

    assert restored.get_balance(alice.address) == 80
    assert restored.get_balance(bob.address) == 20
    assert restored.get_nonce(alice.address) == 1
    assert restored.is_confirmed(tx.txid)
    assert restored.validate_chain()


def test_modified_transaction_file_rejected(tmp_path):
    path = tmp_path / "chain.json"
    chain = Blockchain(difficulty=1)
    miner = Wallet.generate()

    chain.mine_pending(miner.address)
    save_chain(chain, str(path))

    data = json.loads(path.read_text(encoding="utf-8"))
    data["blocks"][1]["transactions"][0]["amount"] = 5000

    path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_chain(str(path))


def test_modified_previous_hash_rejected(tmp_path):
    path = tmp_path / "chain.json"
    chain = Blockchain(difficulty=1)
    miner = Wallet.generate()

    chain.mine_pending(miner.address)
    save_chain(chain, str(path))

    data = json.loads(path.read_text(encoding="utf-8"))
    data["blocks"][1]["previous_hash"] = "a" * 64

    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError):
        load_chain(str(path))


def test_invalid_genesis_rejected(tmp_path):
    path = tmp_path / "chain.json"
    chain = Blockchain()

    save_chain(chain, str(path))

    data = json.loads(path.read_text(encoding="utf-8"))
    data["blocks"][0]["timestamp"] = 12345

    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError):
        load_chain(str(path))


def test_invalid_chain_cannot_be_saved(tmp_path):
    path = tmp_path / "chain.json"
    chain = Blockchain()
    miner = Wallet.generate()

    chain.mine_pending(miner.address)
    chain.chain[1].transactions[0].amount = 9999

    with pytest.raises(ValueError, match="CANNOT_SAVE_INVALID_CHAIN"):
        save_chain(chain, str(path))
