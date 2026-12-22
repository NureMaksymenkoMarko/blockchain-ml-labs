
from blockchain.chain import Blockchain
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def main():
    print("ATTACK 01: TRANSACTION TAMPERING")
    print("=" * 50)

    blockchain = Blockchain(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()

    # Give Alice enough funds.
    blockchain.mine_pending(alice.address)

    # Create a legitimate transaction.
    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=10,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    blockchain.add_transaction(tx)
    blockchain.mine_pending(alice.address)

    print("Original transaction amount:", tx.amount)
    print("Original chain valid:", blockchain.validate_chain())
    print("Bob's original balance:", blockchain.get_balance(bob.address))

    original_hash = blockchain.chain[2].hash

    # ATTACK: modify a transaction already included in a block.
    blockchain.chain[2].transactions[1].amount = 1000

    modified_hash = blockchain.chain[2].hash

    print()
    print("ATTACK: Changed confirmed amount from 10 to 1000")
    print("Original block hash:", original_hash)
    print("Modified block hash:", modified_hash)
    print("Transaction signature valid:", tx.verify())
    print("Blockchain valid after attack:", blockchain.validate_chain())

    assert not tx.verify()
    assert not blockchain.validate_chain()

    print()
    print("RESULT: ATTACK REJECTED")


if __name__ == "__main__":
    main()
