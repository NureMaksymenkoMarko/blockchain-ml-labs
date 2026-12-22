
import os

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ValidationError

from blockchain.block import Block
from blockchain.chain import Blockchain
from blockchain.consensus import adopt_chain, cumulative_work
from blockchain.transaction import Transaction
from blockchain.merkle_proof import create_merkle_proof, verify_merkle_proof
from network.web_explorer import explorer_page
from network.peers import PeerManager


class TransactionData(BaseModel):
    sender: str
    recipient: str
    amount: int
    fee: int
    nonce: int
    public_key: str
    signature: str


class MineRequest(BaseModel):
    miner_address: str


class PeerRequest(BaseModel):
    url: str


class BlockData(BaseModel):
    index: int
    previous_hash: str
    timestamp: int
    difficulty: int
    nonce: int
    transactions: list[TransactionData]


def serialize_block(block: Block) -> dict:
    return {
        "index": block.index,
        "previous_hash": block.previous_hash,
        "timestamp": block.timestamp,
        "difficulty": block.difficulty,
        "nonce": block.nonce,
        "hash": block.hash,
        "merkle_root": block.merkle_root,
        "transactions": [
            tx.to_dict() for tx in block.transactions
        ],
    }


def deserialize_block(data: dict) -> Block:
    """Reconstruct a block and verify its advertised hashes."""
    if not isinstance(data, dict):
        raise ValueError("INVALID_BLOCK_DATA")

    required = {
        "index", "previous_hash", "timestamp",
        "difficulty", "nonce", "transactions",
        "hash", "merkle_root",
    }

    if set(data) != required:
        raise ValueError("INVALID_BLOCK_FIELDS")

    parsed = BlockData.model_validate(data)

    block = Block(
        index=parsed.index,
        previous_hash=parsed.previous_hash,
        timestamp=parsed.timestamp,
        difficulty=parsed.difficulty,
        nonce=parsed.nonce,
        transactions=[
            Transaction(**tx.model_dump())
            for tx in parsed.transactions
        ],
    )

    if block.hash != data["hash"]:
        raise ValueError("BLOCK_HASH_MISMATCH")

    if block.merkle_root != data["merkle_root"]:
        raise ValueError("MERKLE_ROOT_MISMATCH")

    return block


def create_app(difficulty: int = 1) -> FastAPI:
    app = FastAPI(
        title="Blockchain PZ1 Node",
        description="Educational Proof-of-Work blockchain network",
        version="1.2.0",
    )

    app.state.blockchain = Blockchain(difficulty=difficulty)
    app.state.peers = PeerManager()

    @app.get("/explorer", include_in_schema=True)
    def web_explorer():
        return explorer_page()

    @app.get("/proof/{block_index}/{tx_index}")
    def transaction_proof(block_index: int, tx_index: int):
        chain = app.state.blockchain
        if block_index < 0 or block_index >= len(chain.chain):
            raise HTTPException(status_code=404, detail="BLOCK_NOT_FOUND")
        block = chain.chain[block_index]
        if tx_index < 0 or tx_index >= len(block.transactions):
            raise HTTPException(status_code=404, detail="TRANSACTION_NOT_FOUND")
        txids = [tx.txid for tx in block.transactions]
        proof = create_merkle_proof(txids, tx_index)
        return {
            "block_index": block_index,
            "block_hash": block.hash,
            "txid": txids[tx_index],
            "merkle_root": block.merkle_root,
            "proof": proof,
            "verified": verify_merkle_proof(txids[tx_index], block.merkle_root, proof),
        }

    @app.get("/health")
    def health():
        chain = app.state.blockchain

        return {
            "status": "ok",
            "height": len(chain.chain) - 1,
            "valid": chain.validate_chain(),
            "difficulty": chain.expected_difficulty(chain.chain),
            "peers": len(app.state.peers.get_peers()),
            "cumulative_work": cumulative_work(chain.chain),
        }

    @app.get("/chain")
    def get_chain():
        chain = app.state.blockchain

        return {
            "length": len(chain.chain),
            "valid": chain.validate_chain(),
            "cumulative_work": cumulative_work(chain.chain),
            "blocks": [
                serialize_block(block)
                for block in chain.chain
            ],
        }

    @app.get("/balance/{address}")
    def get_balance(address: str):
        chain = app.state.blockchain

        try:
            return {
                "address": address,
                "balance": chain.get_balance(address),
                "nonce": chain.get_nonce(address),
            }
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

    @app.get("/mempool")
    def get_mempool():
        chain = app.state.blockchain

        return {
            "count": len(chain.mempool),
            "transactions": [
                tx.to_dict()
                for tx in chain.mempool.get_transactions()
            ],
        }

    @app.get("/peers")
    def get_peers():
        peers = app.state.peers.get_peers()

        return {
            "count": len(peers),
            "peers": peers,
        }

    @app.post("/peers")
    def add_peer(request: PeerRequest):
        try:
            peer = app.state.peers.add_peer(request.url)

            return {
                "status": "added",
                "peer": peer,
                "peers": app.state.peers.get_peers(),
            }
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

    @app.post("/transactions")
    def submit_transaction(data: TransactionData):
        chain = app.state.blockchain

        try:
            tx = Transaction(**data.model_dump())
            txid = chain.add_transaction(tx)

        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

        broadcast = app.state.peers.broadcast(
            "/transactions",
            tx.to_dict(),
        )

        return {
            "status": "accepted",
            "txid": txid,
            "broadcast": broadcast,
        }

    @app.post("/mine")
    def mine_block(request: MineRequest):
        chain = app.state.blockchain

        try:
            block = chain.mine_pending(
                request.miner_address
            )

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

        block_data = serialize_block(block)

        broadcast = app.state.peers.broadcast(
            "/blocks",
            block_data,
        )

        return {
            "status": "mined",
            "block": block_data,
            "broadcast": broadcast,
        }

    @app.post("/blocks")
    def receive_block(data: BlockData):
        chain = app.state.blockchain

        try:
            block = Block(
                index=data.index,
                previous_hash=data.previous_hash,
                timestamp=data.timestamp,
                difficulty=data.difficulty,
                nonce=data.nonce,
                transactions=[
                    Transaction(**tx.model_dump())
                    for tx in data.transactions
                ],
            )

            if block.hash in chain.accepted_hashes:
                return {
                    "status": "already_known",
                    "hash": block.hash,
                }

            chain.add_block(block)

        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

        broadcast = app.state.peers.broadcast(
            "/blocks",
            serialize_block(block),
        )

        return {
            "status": "accepted",
            "hash": block.hash,
            "height": len(chain.chain) - 1,
            "broadcast": broadcast,
        }

    @app.post("/sync")
    def synchronize():
        """
        Fetch peer chains, verify them, and adopt a stronger chain.

        A peer's reported cumulative work is not trusted:
        work is recalculated from its validated blocks.
        """
        chain = app.state.blockchain

        if not chain.validate_chain():
            raise HTTPException(
                status_code=409,
                detail="LOCAL_CHAIN_INVALID",
            )

        work_before = cumulative_work(chain.chain)
        adopted_from = None
        peer_results = {}

        for peer in app.state.peers.get_peers():
            try:
                response = httpx.get(
                    f"{peer}/chain",
                    timeout=5.0,
                )
                response.raise_for_status()

                payload = response.json()

                if not isinstance(payload, dict):
                    raise ValueError("INVALID_PEER_RESPONSE")

                if payload.get("valid") is not True:
                    raise ValueError("PEER_REPORTS_INVALID_CHAIN")

                raw_blocks = payload.get("blocks")

                if not isinstance(raw_blocks, list):
                    raise ValueError("INVALID_PEER_BLOCKS")

                candidate = [
                    deserialize_block(item)
                    for item in raw_blocks
                ]

                # adopt_chain independently validates all blocks.
                adopted = adopt_chain(chain, candidate)

                if adopted:
                    adopted_from = peer
                    peer_results[peer] = "ADOPTED"
                else:
                    peer_results[peer] = "NOT_STRONGER"

            except (
                httpx.HTTPError,
                ValueError,
                TypeError,
                KeyError,
                ValidationError,
            ) as exc:
                peer_results[peer] = (
                    f"REJECTED: {type(exc).__name__}"
                )

        return {
            "status": (
                "updated" if adopted_from else "unchanged"
            ),
            "adopted_from": adopted_from,
            "height": len(chain.chain) - 1,
            "work_before": work_before,
            "work_after": cumulative_work(chain.chain),
            "valid": chain.validate_chain(),
            "peer_results": peer_results,
            "mempool_count": len(chain.mempool),
        }

    return app


difficulty = int(
    os.getenv("BLOCKCHAIN_DIFFICULTY", "1")
)

app = create_app(difficulty=difficulty)
