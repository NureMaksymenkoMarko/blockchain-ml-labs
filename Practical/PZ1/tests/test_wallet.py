
from blockchain.wallet import Wallet, address_from_public_key, verify_signature


def test_wallet_generates_unique_addresses():
    alice = Wallet.generate()
    bob = Wallet.generate()

    assert alice.address != bob.address
    assert len(alice.address) == 64


def test_wallet_address_is_deterministic():
    wallet = Wallet.generate()

    assert wallet.address == address_from_public_key(wallet.public_key_bytes)


def test_valid_signature():
    wallet = Wallet.generate()
    message = b"Transfer 10 coins"

    signature = wallet.sign(message)

    assert wallet.verify(message, signature)
    assert verify_signature(wallet.public_key_hex, message, signature)


def test_modified_message_rejected():
    wallet = Wallet.generate()
    signature = wallet.sign(b"Transfer 10 coins")

    assert not wallet.verify(b"Transfer 100 coins", signature)


def test_wrong_public_key_rejected():
    alice = Wallet.generate()
    bob = Wallet.generate()

    signature = alice.sign(b"Transaction")

    assert not verify_signature(
        bob.public_key_hex,
        b"Transaction",
        signature,
    )


def test_invalid_signature_rejected():
    wallet = Wallet.generate()

    assert not wallet.verify(b"Transaction", "00" * 64)


def test_invalid_public_key_rejected():
    try:
        address_from_public_key(b"invalid")
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid public key was accepted")
