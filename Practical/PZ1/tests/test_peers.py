
import pytest

from network.peers import PeerManager


def test_add_local_peer():
    manager = PeerManager()

    result = manager.add_peer("http://127.0.0.1:8002")

    assert result == "http://127.0.0.1:8002"
    assert len(manager.get_peers()) == 1


def test_localhost_normalized():
    manager = PeerManager()

    manager.add_peer("http://localhost:8003/")

    assert manager.get_peers() == [
        "http://127.0.0.1:8003"
    ]


def test_duplicate_peer_not_added():
    manager = PeerManager()

    manager.add_peer("http://127.0.0.1:8002")
    manager.add_peer("http://localhost:8002")

    assert len(manager.get_peers()) == 1


def test_external_host_rejected():
    manager = PeerManager()

    with pytest.raises(ValueError, match="INVALID_PEER_URL"):
        manager.add_peer("http://example.com:8002")


def test_invalid_port_rejected():
    manager = PeerManager()

    with pytest.raises(ValueError, match="INVALID_PEER_URL"):
        manager.add_peer("http://127.0.0.1:9999")


def test_https_rejected():
    manager = PeerManager()

    with pytest.raises(ValueError, match="INVALID_PEER_URL"):
        manager.add_peer("https://127.0.0.1:8002")


def test_broadcast_without_peers():
    manager = PeerManager()

    assert manager.broadcast("/blocks", {}) == {}
