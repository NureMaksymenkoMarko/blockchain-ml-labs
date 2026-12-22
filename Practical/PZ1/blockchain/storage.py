
import json
import os
from pathlib import Path

from blockchain.block import Block
from blockchain.chain import Blockchain
from blockchain.transaction import Transaction


def save_chain(chain: Blockchain, filename: str) -> None:
    """Save a verified blockchain to a JSON file."""
    if not chain.validate_chain():
        raise ValueError("CANNOT_SAVE_INVALID_CHAIN")

    data = {
        "version": 1,
        "difficulty": chain.difficulty,
        "blocks": [],
    }

    for block in chain.chain:
        data["blocks"].append({
            "index": block.index,
            "previous_hash": block.previous_hash,
            "timestamp": block.timestamp,
            "difficulty": block.difficulty,
            "nonce": block.nonce,
            "hash": block.hash,
            "transactions": [
                tx.to_dict() for tx in block.transactions
            ],
        })

    path = Path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Write a temporary file before replacing the original.
    temporary = path.with_name(path.name + ".tmp")

    with temporary.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)

    os.replace(temporary, path)


def load_chain(filename: str) -> Blockchain:
    """Load blocks and independently validate their contents."""
    path = Path(filename)

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    try:
        if not isinstance(data, dict):
            raise ValueError("INVALID_CHAIN_FILE")

        if data.get("version") != 1:
            raise ValueError("UNSUPPORTED_FILE_VERSION")

        difficulty = data["difficulty"]
        saved_blocks = data["blocks"]

        if (
            type(difficulty) is not int
            or not 0 <= difficulty <= 4
            or not isinstance(saved_blocks, list)
            or not saved_blocks
        ):
            raise ValueError("INVALID_CHAIN_FILE")

        chain = Blockchain(difficulty=difficulty)
        blocks = []

        for item in saved_blocks:
            if not isinstance(item, dict):
                raise ValueError("INVALID_BLOCK_DATA")

            required_block_fields = {
                "index", "previous_hash", "timestamp",
                "difficulty", "nonce", "hash",
                "transactions",
            }

            if set(item) != required_block_fields:
                raise ValueError("INVALID_BLOCK_FIELDS")

            for name in ("index", "timestamp", "difficulty", "nonce"):
                if type(item[name]) is not int or item[name] < 0:
                    raise ValueError("INVALID_BLOCK_FIELD_TYPE")

            if not isinstance(item["previous_hash"], str):
                raise ValueError("INVALID_PREVIOUS_HASH")

            if not isinstance(item["hash"], str):
                raise ValueError("INVALID_SAVED_HASH")

            if not isinstance(item["transactions"], list):
                raise ValueError("INVALID_TRANSACTIONS")

            transactions = []

            for tx_data in item["transactions"]:
                if not isinstance(tx_data, dict):
                    raise ValueError("INVALID_TRANSACTION_DATA")

                fields = {
                    "sender", "recipient", "amount",
                    "fee", "nonce", "public_key", "signature",
                }

                if set(tx_data) != fields:
                    raise ValueError("INVALID_TRANSACTION_FIELDS")

                for name in ("sender", "recipient", "public_key", "signature"):
                    if not isinstance(tx_data[name], str):
                        raise ValueError("INVALID_TRANSACTION_FIELD_TYPE")

                for name in ("amount", "fee", "nonce"):
                    if type(tx_data[name]) is not int:
                        raise ValueError("INVALID_TRANSACTION_FIELD_TYPE")

                transactions.append(Transaction(**tx_data))

            block = Block(
                index=item["index"],
                previous_hash=item["previous_hash"],
                transactions=transactions,
                difficulty=item["difficulty"],
                timestamp=item["timestamp"],
                nonce=item["nonce"],
            )

            if block.hash != item["hash"]:
                raise ValueError("BLOCK_HASH_MISMATCH")

            blocks.append(block)

        # Reconstruct state from the blocks, not from saved balances.
        chain.chain = blocks
        chain.accepted_hashes = [block.hash for block in blocks]

        if not chain.validate_chain():
            raise ValueError("INVALID_BLOCKCHAIN_HISTORY")

        return chain

    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("INVALID_CHAIN_FILE") from exc
