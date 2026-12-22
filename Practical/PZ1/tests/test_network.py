
from fastapi.testclient import TestClient

from blockchain.wallet import Wallet
from network.node import create_app


def make_client():
    app = create_app(difficulty=1)
    return TestClient(app)


def test_node_health():
    with make_client() as client:
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert response.json()["height"] == 0
        assert response.json()["valid"] is True


def test_genesis_chain_endpoint():
    with make_client() as client:
        response = client.get("/chain")

        assert response.status_code == 200
        assert response.json()["length"] == 1
        assert response.json()["valid"] is True


def test_mining_via_api():
    miner = Wallet.generate()

    with make_client() as client:
        response = client.post(
            "/mine",
            json={"miner_address": miner.address},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "mined"
        assert response.json()["block"]["index"] == 1

        balance = client.get(
            f"/balance/{miner.address}"
        ).json()

        assert balance["balance"] == 50


def test_invalid_transaction_rejected():
    alice = Wallet.generate()
    bob = Wallet.generate()

    with make_client() as client:
        response = client.post(
            "/transactions",
            json={
                "sender": alice.address,
                "recipient": bob.address,
                "amount": 10,
                "fee": 1,
                "nonce": 0,
                "public_key": alice.public_key_hex,
                "signature": "00" * 64,
            },
        )

        assert response.status_code == 400


def test_invalid_miner_address_rejected():
    with make_client() as client:
        response = client.post(
            "/mine",
            json={"miner_address": "invalid"},
        )

        assert response.status_code == 400


def test_independent_nodes():
    first = create_app(difficulty=1)
    second = create_app(difficulty=1)

    miner = Wallet.generate()

    with TestClient(first) as node1, TestClient(second) as node2:
        result = node1.post(
            "/mine",
            json={"miner_address": miner.address},
        )

        assert result.status_code == 200
        assert node1.get("/health").json()["height"] == 1
        assert node2.get("/health").json()["height"] == 0


def test_receive_valid_block():
    first = create_app(difficulty=1)
    second = create_app(difficulty=1)

    miner = Wallet.generate()

    with TestClient(first) as node1, TestClient(second) as node2:
        mined = node1.post(
            "/mine",
            json={"miner_address": miner.address},
        )

        block = mined.json()["block"]

        received = node2.post("/blocks", json=block)

        assert received.status_code == 200
        assert node2.get("/health").json()["height"] == 1
        assert node2.get("/health").json()["valid"] is True
