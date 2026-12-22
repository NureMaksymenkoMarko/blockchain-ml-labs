
import json
import time
import urllib.error
import urllib.request
from pathlib import Path


PORTS = [8001, 8002, 8003]
OUTPUT_DIR = Path("reports") / "network"


def get_json(url: str) -> dict:
    with urllib.request.urlopen(
        url,
        timeout=5,
    ) as response:
        return json.load(response)


def inspect_node(port: int) -> dict:
    base_url = f"http://127.0.0.1:{port}"

    result = {
        "port": port,
        "url": base_url,
        "online": False,
        "valid": False,
        "height": None,
        "cumulative_work": None,
        "tip_hash": None,
        "peers": None,
        "error": None,
    }

    try:
        health = get_json(f"{base_url}/health")
        chain = get_json(f"{base_url}/chain")

        blocks = chain["blocks"]

        if not blocks:
            raise ValueError("EMPTY_BLOCKCHAIN")

        result["online"] = True
        result["valid"] = (
            health["valid"] is True
            and chain["valid"] is True
        )

        result["height"] = health["height"]

        result["cumulative_work"] = (
            health["cumulative_work"]
        )

        result["tip_hash"] = blocks[-1]["hash"]
        result["peers"] = health["peers"]

        if result["height"] != len(blocks) - 1:
            result["valid"] = False
            result["error"] = "HEIGHT_MISMATCH"

        if (
            result["cumulative_work"]
            != chain["cumulative_work"]
        ):
            result["valid"] = False
            result["error"] = "WORK_MISMATCH"

    except (
        urllib.error.URLError,
        TimeoutError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
    ) as exc:
        result["error"] = (
            f"{type(exc).__name__}: {exc}"
        )

    return result


def audit_network(nodes: list[dict]) -> dict:
    all_online = all(
        node["online"]
        for node in nodes
    )

    all_valid = all(
        node["valid"]
        for node in nodes
    )

    online_nodes = [
        node
        for node in nodes
        if node["online"]
    ]

    tip_hashes = {
        node["tip_hash"]
        for node in online_nodes
    }

    heights = {
        node["height"]
        for node in online_nodes
    }

    work_values = {
        node["cumulative_work"]
        for node in online_nodes
    }

    synchronized = (
        all_online
        and all_valid
        and len(tip_hashes) == 1
        and len(heights) == 1
        and len(work_values) == 1
    )

    return {
        "all_online": all_online,
        "all_valid": all_valid,
        "synchronized": synchronized,
        "checked_nodes": len(nodes),
        "online_nodes": len(online_nodes),
    }


def main() -> None:
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("BLOCKCHAIN PZ1 — NETWORK AUDITOR")
    print("=" * 65)

    nodes = [
        inspect_node(port)
        for port in PORTS
    ]

    for node in nodes:
        print()
        print(f"NODE {node['port']}")
        print("-" * 45)

        print(f"Online:          {node['online']}")
        print(f"Valid:           {node['valid']}")
        print(f"Height:          {node['height']}")
        print(
            f"Cumulative work: {node['cumulative_work']}"
        )
        print(f"Connected peers: {node['peers']}")
        print(f"Tip hash:        {node['tip_hash']}")

        if node["error"]:
            print(f"Error:           {node['error']}")

    summary = audit_network(nodes)

    print()
    print("NETWORK SUMMARY")
    print("=" * 65)

    print(f"Checked nodes: {summary['checked_nodes']}")
    print(f"Online nodes:  {summary['online_nodes']}")
    print(f"All valid:     {summary['all_valid']}")
    print(f"Synchronized:  {summary['synchronized']}")

    report = {
        "audit_timestamp_ns": time.time_ns(),
        "summary": summary,
        "nodes": nodes,
    }

    report_path = OUTPUT_DIR / "network_audit.json"

    with report_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
        )

    print()
    print(f"Report saved: {report_path}")

    if summary["synchronized"]:
        print("RESULT: NETWORK AUDIT PASSED")
    else:
        print("RESULT: NETWORK AUDIT FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
