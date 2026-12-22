
from blockchain.chain import Blockchain
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


def main():
    print("ATTACK 03: FORGED DIGITAL SIGNATURE")
    print("=" * 55)

    chain = Blockchain(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()
    attacker = Wallet.generate()

    # Fund Alice's legitimate wallet.
    chain.mine_pending(alice.address)

    print("Alice balance:", chain.get_balance(alice.address))
    print("Attacker balance:", chain.get_balance(attacker.address))
    print("Original chain valid:", chain.validate_chain())

    # ATTACK: Try sending Alice's funds to the attacker.
    forged_tx = Transaction(
        sender=alice.address,
        recipient=attacker.address,
        amount=40,
        fee=1,
        nonce=0,
    )

    # Attacker signs using their OWN private key,
    # but claims that Alice is the sender.
    forged_tx.public_key = attacker.public_key_hex
    forged_tx.signature = attacker.sign(
        forged_tx.signing_bytes()
    )

    print()
    print("ATTACK: Attacker attempts to spend Alice's coins")
    print("Claimed sender:", forged_tx.sender)
    print("Actual signing key belongs to:", attacker.address)
    print("Signature verification:", forged_tx.verify())

    rejected = False

    try:
        chain.add_transaction(forged_tx)
    except ValueError as exc:
        rejected = True
        print("Mempool rejection reason:", str(exc))

    print()
    print("Transaction rejected:", rejected)
    print("Alice balance after attack:", chain.get_balance(alice.address))
    print("Attacker balance after attack:", chain.get_balance(attacker.address))
    print("Blockchain valid:", chain.validate_chain())

    assert rejected
    assert not forged_tx.verify()
    assert chain.get_balance(alice.address) == 50
    assert chain.get_balance(attacker.address) == 0
    assert chain.validate_chain()

    print()
    print("RESULT: ATTACK REJECTED")


if __name__ == "__main__":
    main()
