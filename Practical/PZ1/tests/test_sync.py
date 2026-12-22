
from fastapi.testclient import TestClient

from blockchain.transaction import Transaction
from blockchain.wallet import Wallet
from network.node import create_app


class FakeResponse:
    """Simulate a peer's HTTP response."""

    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def connect_mock_peer(client):
    result = client.post(
        "/peers",
        json={"url": "http://127.0.0.1:8002"},
    )
    assert result.status_code == 200


def mock_peer_chain(monkeypatch, payload):
    def fake_get(url, timeout):
        assert url == "http://127.0.0.1:8002/chain"
        return FakeResponse(payload)

    monkeypatch.setattr(
        "network.node.httpx.get",
        fake_get,
    )


def test_sync_adopts_stronger_chain(monkeypatch):
    local = create_app(difficulty=1)
    remote = create_app(difficulty=1)
    miner = Wallet.generate()

    with TestClient(local) as node1, TestClient(remote) as node2:
        node1.post(
            "/mine",
            json={"miner_address": miner.address},
        )

        for _ in range(2):
            node2.post(
                "/mine",
                json={"miner_address": miner.address},
            )

        connect_mock_peer(node1)
        mock_peer_chain(
            monkeypatch,
            node2.get("/chain").json(),
        )

        result = node1.post("/sync")

        assert result.status_code == 200
        assert result.json()["status"] == "updated"
        assert result.json()["height"] == 2
        assert result.json()["valid"] is True

        assert (
            node1.get("/chain").json()["blocks"][-1]["hash"]
            == node2.get("/chain").json()["blocks"][-1]["hash"]
        )


def test_sync_keeps_stronger_local_chain(monkeypatch):
    local = create_app(difficulty=1)
    remote = create_app(difficulty=1)
    miner = Wallet.generate()

    with TestClient(local) as node1, TestClient(remote) as node2:
        for _ in range(2):
            node1.post(
                "/mine",
                json={"miner_address": miner.address},
            )

        node2.post(
            "/mine",
            json={"miner_address": miner.address},
        )

        original_tip = node1.get("/chain").json()["blocks"][-1]["hash"]

        connect_mock_peer(node1)
        mock_peer_chain(
            monkeypatch,
            node2.get("/chain").json(),
        )

        result = node1.post("/sync")

        assert result.status_code == 200
        assert result.json()["status"] == "unchanged"
        assert result.json()["height"] == 2
        assert (
            node1.get("/chain").json()["blocks"][-1]["hash"]
            == original_tip
        )


def test_sync_rejects_tampered_chain(monkeypatch):
    local = create_app(difficulty=1)
    remote = create_app(difficulty=1)
    miner = Wallet.generate()

    with TestClient(local) as node1, TestClient(remote) as node2:
        for _ in range(2):
            node2.post(
                "/mine",
                json={"miner_address": miner.address},
            )

        forged = node2.get("/chain").json()
        forged["blocks"][1]["transactions"][0]["amount"] = 9999

        connect_mock_peer(node1)
        mock_peer_chain(monkeypatch, forged)

        result = node1.post("/sync")

        assert result.status_code == 200
        assert result.json()["status"] == "unchanged"
        assert result.json()["height"] == 0
        assert result.json()["valid"] is True


def test_sync_restores_orphaned_transaction(monkeypatch):
    local = create_app(difficulty=1)
    remote = create_app(difficulty=1)

    alice = Wallet.generate()
    bob = Wallet.generate()

    with TestClient(local) as node1, TestClient(remote) as node2:
        node1.post(
            "/mine",
            json={"miner_address": alice.address},
        )

        node2.post(
            "/mine",
            json={"miner_address": alice.address},
        )

        tx = Transaction(
            sender=alice.address,
            recipient=bob.address,
            amount=10,
            fee=1,
            nonce=0,
        )
        tx.sign(alice)

        assert node1.post(
            "/transactions",
            json=tx.to_dict(),
        ).status_code == 200

        node1.post(
            "/mine",
            json={"miner_address": alice.address},
        )

        # A competing branch grows without that transaction.
        for _ in range(2):
            node2.post(
                "/mine",
                json={"miner_address": alice.address},
            )

        connect_mock_peer(node1)
        mock_peer_chain(
            monkeypatch,
            node2.get("/chain").json(),
        )

        result = node1.post("/sync")

        assert result.status_code == 200
        assert result.json()["status"] == "updated"
        assert result.json()["mempool_count"] == 1

        pending = node1.get("/mempool").json()

        assert pending["count"] == 1
        assert pending["transactions"][0]["sender"] == alice.address
        assert pending["transactions"][0]["amount"] == 10

        # The restored transaction can be mined again.
        mined = node1.post(
            "/mine",
            json={"miner_address": alice.address},
        )

        assert mined.status_code == 200
        assert node1.get("/health").json()["valid"] is True
