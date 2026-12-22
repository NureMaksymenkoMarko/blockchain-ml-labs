
from fastapi.testclient import TestClient

from blockchain.transaction import Transaction
from blockchain.wallet import Wallet
from network.node import create_app
from network.peers import PeerManager


def test_peer_registration():
    app = create_app()

    with TestClient(app) as client:
        response = client.post(
            "/peers",
            json={"url": "http://127.0.0.1:8002"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "added"

        result = client.get("/peers").json()

        assert result["count"] == 1
        assert result["peers"] == [
            "http://127.0.0.1:8002"
        ]


def test_invalid_peer_rejected():
    app = create_app()

    with TestClient(app) as client:
        response = client.post(
            "/peers",
            json={"url": "http://example.com:8002"},
        )

        assert response.status_code == 400


def test_mining_broadcasts_block(monkeypatch):
    calls = []

    def fake_broadcast(self, endpoint, data):
        calls.append((endpoint, data))
        return {"http://127.0.0.1:8002": "200"}

    monkeypatch.setattr(
        PeerManager,
        "broadcast",
        fake_broadcast,
    )

    app = create_app(difficulty=1)
    miner = Wallet.generate()

    with TestClient(app) as client:
        response = client.post(
            "/mine",
            json={"miner_address": miner.address},
        )

        assert response.status_code == 200
        assert len(calls) == 1
        assert calls[0][0] == "/blocks"
        assert calls[0][1]["index"] == 1


def test_transaction_broadcast(monkeypatch):
    calls = []

    def fake_broadcast(self, endpoint, data):
        calls.append((endpoint, data))
        return {}

    monkeypatch.setattr(
        PeerManager,
        "broadcast",
        fake_broadcast,
    )

    app = create_app(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()

    with TestClient(app) as client:
        # Provide Alice with funds.
        mined = client.post(
            "/mine",
            json={"miner_address": alice.address},
        )
        assert mined.status_code == 200

        calls.clear()

        tx = Transaction(
            sender=alice.address,
            recipient=bob.address,
            amount=10,
            fee=1,
            nonce=0,
        )
        tx.sign(alice)

        response = client.post(
            "/transactions",
            json=tx.to_dict(),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "accepted"
        assert len(calls) == 1
        assert calls[0][0] == "/transactions"
        assert calls[0][1]["sender"] == alice.address
