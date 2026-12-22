import hashlib

from fastapi.testclient import TestClient

from blockchain.merkle import merkle_root
from blockchain.merkle_proof import create_merkle_proof, verify_merkle_proof
from blockchain.wallet import Wallet
from network.node import create_app


def txids(n):
    return [hashlib.sha256(str(i).encode()).hexdigest() for i in range(n)]


def test_merkle_proofs_even_and_odd():
    for n in (1, 2, 3, 4, 5, 8):
        leaves = txids(n)
        root = merkle_root(leaves)
        for index in range(n):
            proof = create_merkle_proof(leaves, index)
            assert verify_merkle_proof(leaves[index], root, proof)


def test_merkle_proof_invalid_tx_and_root():
    leaves = txids(3)
    proof = create_merkle_proof(leaves, 1)
    assert not verify_merkle_proof(leaves[0], merkle_root(leaves), proof)
    assert not verify_merkle_proof(leaves[1], 'f' * 64, proof)


def test_merkle_proof_rejects_corrupt_sibling_and_index():
    leaves = txids(3)
    proof = create_merkle_proof(leaves, 0)
    assert not verify_merkle_proof(leaves[0], merkle_root(leaves), [{'position':'left','hash':'zz'}])
    try:
        create_merkle_proof(leaves, 4)
        assert False, 'Must reject invalid index'
    except ValueError:
        pass


def test_proof_endpoint_and_invalid_index():
    app = create_app()
    with TestClient(app) as client:
        miner = Wallet.generate()
        assert client.post('/mine', json={'miner_address':miner.address}).status_code == 200
        res = client.get('/proof/1/0')
        assert res.status_code == 200
        data = res.json()
        assert data['verified'] is True
        assert verify_merkle_proof(data['txid'], data['merkle_root'], data['proof'])
        assert client.get('/proof/5/0').status_code == 404
        assert client.get('/proof/1/1').status_code == 404


def test_web_explorer_page_and_metadata():
    with TestClient(create_app()) as client:
        res = client.get('/explorer')
        assert res.status_code == 200
        assert 'text/html' in res.headers['content-type']
        assert 'Історія блоків' in res.text
        assert "get('/health')" in res.text
        assert "get('/chain')" in res.text
        assert "get('/mempool')" in res.text


def test_cli_wallet(capsys):
    from scripts.create_wallet import main
    main()
    out = capsys.readouterr().out
    assert 'WALLET CREATED' in out
    assert 'Private key: NOT EXPORTED' in out
