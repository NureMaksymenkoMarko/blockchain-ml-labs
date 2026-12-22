
from blockchain.block import Block
from blockchain.mempool import Mempool
from blockchain.transaction import Transaction


class Blockchain:
    """Account-based blockchain with adaptive Proof of Work."""

    MINING_REWARD = 50
    COINBASE_SENDER = "COINBASE"

    ADJUSTMENT_INTERVAL = 3
    TARGET_BLOCK_TIME_NS = 10_000_000_000
    MAX_DIFFICULTY = 4

    def __init__(self, difficulty: int = 1):
        if type(difficulty) is not int or not 0 <= difficulty <= 4:
            raise ValueError("Difficulty must be between 0 and 4")

        self.difficulty = difficulty

        # All nodes begin with the same deterministic genesis block.
        genesis = Block(
            index=0,
            previous_hash="0" * 64,
            transactions=[],
            difficulty=0,
            timestamp=0,
            nonce=0,
        )

        self.chain = [genesis]
        self.accepted_hashes = [genesis.hash]

        self.mempool = Mempool(
            get_balance=self.get_balance,
            get_nonce=self.get_nonce,
            is_confirmed=self.is_confirmed,
        )

    @staticmethod
    def _valid_address(address: str) -> bool:
        if not isinstance(address, str) or len(address) != 64:
            return False

        try:
            bytes.fromhex(address)
            return True
        except ValueError:
            return False

    def expected_difficulty(self, previous_blocks: list[Block]) -> int:
        """Calculate the required difficulty for the next block."""
        if len(previous_blocks) <= self.ADJUSTMENT_INTERVAL:
            return self.difficulty

        mined_count = len(previous_blocks) - 1

        if mined_count % self.ADJUSTMENT_INTERVAL != 0:
            return previous_blocks[-1].difficulty

        recent = previous_blocks[-self.ADJUSTMENT_INTERVAL:]

        actual_time = recent[-1].timestamp - recent[0].timestamp

        target_time = (
            (self.ADJUSTMENT_INTERVAL - 1)
            * self.TARGET_BLOCK_TIME_NS
        )

        current = previous_blocks[-1].difficulty

        if actual_time < target_time // 2:
            return min(current + 1, self.MAX_DIFFICULTY)

        if actual_time > target_time * 2:
            return max(current - 1, 0)

        return current

    def _replay(self, blocks: list[Block]):
        """
        Verify blockchain history and rebuild account balances.

        Every block and every transaction is independently validated.
        """
        balances: dict[str, int] = {}
        nonces: dict[str, int] = {}
        confirmed: set[str] = set()

        if not blocks:
            raise ValueError("EMPTY_BLOCKCHAIN")

        genesis = blocks[0]

        expected_genesis = Block(
            index=0,
            previous_hash="0" * 64,
            transactions=[],
            difficulty=0,
            timestamp=0,
            nonce=0,
        )

        if genesis.hash != expected_genesis.hash:
            raise ValueError("INVALID_GENESIS")

        for index, block in enumerate(blocks[1:], start=1):
            previous = blocks[index - 1]

            if block.index != index:
                raise ValueError("INVALID_BLOCK_INDEX")

            if block.previous_hash != previous.hash:
                raise ValueError("INVALID_PREVIOUS_HASH")

            expected = self.expected_difficulty(blocks[:index])

            if block.difficulty != expected:
                raise ValueError("INVALID_DIFFICULTY")

            if block.timestamp < previous.timestamp:
                raise ValueError("INVALID_TIMESTAMP")

            if not block.has_valid_pow():
                raise ValueError("INVALID_PROOF_OF_WORK")

            if not block.transactions:
                raise ValueError("MISSING_COINBASE")

            coinbase = block.transactions[0]

            if coinbase.sender != self.COINBASE_SENDER:
                raise ValueError("INVALID_COINBASE")

            if not self._valid_address(coinbase.recipient):
                raise ValueError("INVALID_MINER_ADDRESS")

            if (
                coinbase.nonce != index
                or coinbase.fee != 0
                or coinbase.public_key != ""
                or coinbase.signature != ""
            ):
                raise ValueError("INVALID_COINBASE")

            total_fees = 0

            for tx in block.transactions[1:]:
                if tx.sender == self.COINBASE_SENDER:
                    raise ValueError("MULTIPLE_COINBASE")

                if not tx.verify():
                    raise ValueError("INVALID_TRANSACTION_SIGNATURE")

                if tx.txid in confirmed:
                    raise ValueError("DUPLICATE_TRANSACTION")

                expected_nonce = nonces.get(tx.sender, 0)

                if tx.nonce != expected_nonce:
                    raise ValueError("INVALID_TRANSACTION_NONCE")

                required = tx.amount + tx.fee

                if balances.get(tx.sender, 0) < required:
                    raise ValueError("INSUFFICIENT_BALANCE")

                balances[tx.sender] -= required

                balances[tx.recipient] = (
                    balances.get(tx.recipient, 0) + tx.amount
                )

                nonces[tx.sender] = expected_nonce + 1
                confirmed.add(tx.txid)
                total_fees += tx.fee

            expected_reward = self.MINING_REWARD + total_fees

            if coinbase.amount != expected_reward:
                raise ValueError("INVALID_MINING_REWARD")

            # The mining reward is credited after regular transactions.
            balances[coinbase.recipient] = (
                balances.get(coinbase.recipient, 0) + expected_reward
            )

        return balances, nonces, confirmed

    def _state(self):
        if not self.validate_chain():
            raise ValueError("BLOCKCHAIN_INVALID")

        return self._replay(self.chain)

    def get_balance(self, address: str) -> int:
        balances, _, _ = self._state()
        return balances.get(address, 0)

    def get_nonce(self, address: str) -> int:
        _, nonces, _ = self._state()
        return nonces.get(address, 0)

    def is_confirmed(self, txid: str) -> bool:
        _, _, confirmed = self._state()
        return txid in confirmed

    def validate_chain(self) -> bool:
        try:
            if len(self.chain) != len(self.accepted_hashes):
                return False

            for block, accepted_hash in zip(
                self.chain,
                self.accepted_hashes,
            ):
                if block.hash != accepted_hash:
                    return False

            self._replay(self.chain)
            return True

        except (ValueError, TypeError, IndexError):
            return False

    def add_block(self, block: Block) -> None:
        """Add a block only when the entire candidate chain is valid."""
        candidate = self.chain + [block]

        self._replay(candidate)

        self.chain.append(block)
        self.accepted_hashes.append(block.hash)

        included = [
            tx.txid
            for tx in block.transactions[1:]
        ]

        self.mempool.remove(included)

    def add_transaction(self, tx: Transaction) -> str:
        return self.mempool.add(tx)

    def mine_pending(self, miner_address: str) -> Block:
        """Mine a block with pending transactions and a miner reward."""
        if not self._valid_address(miner_address):
            raise ValueError("INVALID_MINER_ADDRESS")

        transactions = self.mempool.get_transactions()
        total_fees = sum(tx.fee for tx in transactions)

        coinbase = Transaction(
            sender=self.COINBASE_SENDER,
            recipient=miner_address,
            amount=self.MINING_REWARD + total_fees,
            fee=0,
            nonce=len(self.chain),
        )

        block = Block(
            index=len(self.chain),
            previous_hash=self.chain[-1].hash,
            transactions=[coinbase, *transactions],
            difficulty=self.expected_difficulty(self.chain),
        )

        block.mine()
        self.add_block(block)

        return block
