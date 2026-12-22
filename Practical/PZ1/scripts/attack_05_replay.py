
from blockchain.chain import Blockchain
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def main():
    print("ATTACK 05: TRANSACTION REPLAY")
    print("=" * 55)

    chain = Blockchain(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()

    # Give Alice 50 coins.
    chain.mine_pending(alice.address)

    # Create a legitimate signed transaction.
    tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=15,
        fee=1,
        nonce=0,
    )
    tx.sign(alice)

    print("Transaction signature valid:", tx.verify())
    print("Transaction ID:", tx.txid)

    # Submit and confirm the transaction.
    chain.add_transaction(tx)
    chain.mine_pending(alice.address)

    print()
    print("Original transaction confirmed:", chain.is_confirmed(tx.txid))
    print("Bob balance after confirmation:", chain.get_balance(bob.address))

    # ATTACK: Submit the exact same signed transaction again.
    print()
    print("ATTACK: Replaying the confirmed transaction")

    rejected = False

    try:
        chain.add_transaction(tx)
        print("Replay transaction: ACCEPTED (UNEXPECTED)")
    except ValueError as exc:
        rejected = True
        print("Replay transaction: REJECTED")
        print("Rejection reason:", str(exc))

    print()
    print("Signature still valid:", tx.verify())
    print("Transaction already confirmed:", chain.is_confirmed(tx.txid))
    print("Bob final balance:", chain.get_balance(bob.address))
    print("Blockchain valid:", chain.validate_chain())

    assert rejected
    assert tx.verify()
    assert chain.is_confirmed(tx.txid)
    assert chain.get_balance(bob.address) == 15
    assert chain.validate_chain()

    print()
    print("RESULT: ATTACK REJECTED")


if __name__ == "__main__":
    main()
