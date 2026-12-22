
from blockchain.block import Block
from blockchain.chain import Blockchain
from blockchain.wallet import Wallet


def make_history(timestamps, difficulty=1):
    """Create a synthetic history for difficulty adjustment tests."""
    chain = Blockchain(difficulty=difficulty)
    blocks = [chain.chain[0]]

    for index, timestamp in enumerate(timestamps, start=1):
        blocks.append(
            Block(
                index=index,
                previous_hash=blocks[-1].hash,
                transactions=[],
                difficulty=difficulty,
                timestamp=timestamp,
            )
        )

    return chain, blocks


def test_initial_difficulty():
    chain = Blockchain(difficulty=1)

    assert chain.expected_difficulty(chain.chain) == 1


def test_difficulty_unchanged_before_interval():
    chain, blocks = make_history([
        1_000_000_000,
        2_000_000_000,
    ])

    assert chain.expected_difficulty(blocks) == 1


def test_fast_blocks_increase_difficulty():
    chain, blocks = make_history([
        1_000_000_000,
        2_000_000_000,
        3_000_000_000,
    ])

    assert chain.expected_difficulty(blocks) == 2


def test_slow_blocks_decrease_difficulty():
    chain, blocks = make_history([
        1_000_000_000,
        31_000_000_000,
        61_000_000_000,
    ], difficulty=2)

    assert chain.expected_difficulty(blocks) == 1


def test_normal_speed_keeps_difficulty():
    chain, blocks = make_history([
        1_000_000_000,
        11_000_000_000,
        21_000_000_000,
    ])

    assert chain.expected_difficulty(blocks) == 1


def test_difficulty_does_not_exceed_maximum():
    chain, blocks = make_history([
        1_000_000_000,
        2_000_000_000,
        3_000_000_000,
    ], difficulty=4)

    assert chain.expected_difficulty(blocks) == 4


def test_mining_uses_adjusted_difficulty():
    chain = Blockchain(difficulty=0)
    miner = Wallet.generate()

    for _ in range(3):
        chain.mine_pending(miner.address)

    fourth = chain.mine_pending(miner.address)

    assert fourth.difficulty == 1
    assert fourth.has_valid_pow()
    assert chain.validate_chain()
    assert chain.get_balance(miner.address) == 200
