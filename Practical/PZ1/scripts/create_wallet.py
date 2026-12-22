"""Create an Ed25519 wallet locally without transmitting its private key.

For safety the demo prints public information only; the in-memory secret is
not persisted. Use a secure keystore for any real wallet application.
"""
from blockchain.wallet import Wallet


def main() -> None:
    wallet = Wallet.generate()
    print("WALLET CREATED")
    print("Address:", wallet.address)
    print("Public key:", wallet.public_key_hex)
    print("Private key: NOT EXPORTED (demo only)")


if __name__ == "__main__":
    main()
