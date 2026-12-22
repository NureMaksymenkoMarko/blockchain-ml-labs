
from blockchain.chain import Blockchain
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def main():
    print("ATTACK 04: DOUBLE SPENDING")
    print("=" * 55)

    chain = Blockchain(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()
    charlie = Wallet.generate()

    # Fund Alice with 50 coins.
    chain.mine_pending(alice.address)

    print("Alice initial balance:", chain.get_balance(alice.address))
    print("Blockchain valid:", chain.validate_chain())

    # First legitimate transaction.
    first_tx = Transaction(
        sender=alice.address,
        recipient=bob.address,
        amount=40,
        fee=1,
        nonce=0,
    )
    first_tx.sign(alice)

    # Second transaction tries to spend the same funds.
    second_tx = Transaction(
        sender=alice.address,
        recipient=charlie.address,
        amount=40,
        fee=1,
        nonce=1,
    )
    second_tx.sign(alice)

    print()
    print("First transaction signature valid:", first_tx.verify())
    print("Second transaction signature valid:", second_tx.verify())

    chain.add_transaction(first_tx)
    print("First transaction: ACCEPTED")

    rejected = False

    try:
        chain.add_transaction(second_tx)
        print("Second transaction: ACCEPTED (UNEXPECTED)")
    except ValueError as exc:
        rejected = True
        print("Second transaction: REJECTED")
        print("Rejection reason:", str(exc))

    print()
    print("Mempool transaction count:", len(chain.mempool))
    print("Double spending prevented:", rejected)

    # Mine the legitimate pending transaction.
    chain.mine_pending(alice.address)

    print()
    print("Alice final balance:", chain.get_balance(alice.address))
    print("Bob final balance:", chain.get_balance(bob.address))
    print("Charlie final balance:", chain.get_balance(charlie.address))
    print("Blockchain valid:", chain.validate_chain())

    assert rejected
    assert len(chain.mempool) == 0
    assert chain.get_balance(bob.address) == 40
    assert chain.get_balance(charlie.address) == 0
    assert chain.validate_chain()

    print()
    print("RESULT: ATTACK REJECTED")


if __name__ == "__main__":
    main()
