
from blockchain.chain import Blockchain
from blockchain.wallet import Wallet


def main():
    print("ATTACK 02: HISTORICAL BLOCK RE-MINING")
    print("=" * 55)

    chain = Blockchain(difficulty=1)
    miner = Wallet.generate()

    # Create three confirmed blocks.
    for _ in range(3):
        chain.mine_pending(miner.address)

    assert chain.validate_chain()

    old_block = chain.chain[1]
    next_block = chain.chain[2]

    original_hash = old_block.hash
    next_previous_hash = next_block.previous_hash

    print("Original chain valid:", chain.validate_chain())
    print("Original block #1 hash:", original_hash)
    print("Block #2 previous_hash:", next_previous_hash)
    print("Original links match:", original_hash == next_previous_hash)

    # ATTACK: modify block #1's timestamp.
    old_block.timestamp += 1_000_000_000

    # Re-mine block #1 so it has a valid Proof of Work.
    new_hash, attempts = old_block.mine()

    print()
    print("ATTACK: Block #1 modified and re-mined")
    print("New block #1 hash:", new_hash)
    print("Mining attempts:", attempts)
    print("New Proof of Work valid:", old_block.has_valid_pow())

    print()
    print("Block #2 still references:", next_block.previous_hash)
    print("New block #1 hash:", old_block.hash)

    links_match = (
        next_block.previous_hash == old_block.hash
    )

    print("Links match after attack:", links_match)
    print("Blockchain valid after attack:", chain.validate_chain())

    assert old_block.has_valid_pow()
    assert not links_match
    assert not chain.validate_chain()

    print()
    print("RESULT: ATTACK REJECTED")


if __name__ == "__main__":
    main()
