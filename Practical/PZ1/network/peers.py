
from urllib.parse import urlparse

import httpx


class PeerManager:
    """Manage trusted local blockchain peers."""

    def __init__(self):
        self.peers: set[str] = set()

    def add_peer(self, url: str) -> str:
        url = url.rstrip("/")
        parsed = urlparse(url)

        if (
            parsed.scheme != "http"
            or parsed.hostname not in ("127.0.0.1", "localhost")
            or parsed.port not in (8001, 8002, 8003)
            or parsed.path
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise ValueError("INVALID_PEER_URL")

        normalized = f"http://127.0.0.1:{parsed.port}"
        self.peers.add(normalized)
        return normalized

    def get_peers(self) -> list[str]:
        return sorted(self.peers)

    def broadcast(
        self,
        endpoint: str,
        data: dict,
    ) -> dict[str, str]:
        """Send JSON data to all configured peers."""
        results = {}

        for peer in self.get_peers():
            try:
                response = httpx.post(
                    f"{peer}{endpoint}",
                    json=data,
                    timeout=5.0,
                )
                results[peer] = str(response.status_code)

            except httpx.RequestError:
                results[peer] = "OFFLINE"

        return results
