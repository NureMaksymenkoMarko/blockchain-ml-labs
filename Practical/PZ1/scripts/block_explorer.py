
import argparse
import json
import urllib.error
import urllib.request


def get_json(url: str) -> dict:
    with urllib.request.urlopen(
        url,
        timeout=5,
    ) as response:
        return json.load(response)


def show_block(block: dict) -> None:
    print("-" * 65)
    print(f"Block #{block['index']}")
    print(f"Hash:       {block['hash']}")
    print(f"Previous:   {block['previous_hash']}")
    print(f"Merkle root:{block['merkle_root']}")
    print(f"Timestamp:  {block['timestamp']}")
    print(f"Difficulty: {block['difficulty']}")
    print(f"Nonce:      {block['nonce']}")

    transactions = block["transactions"]
    print(f"Transactions: {len(transactions)}")

    for number, tx in enumerate(transactions, start=1):
        print(f"  Transaction #{number}")
        print(f"    From:   {tx['sender']}")
        print(f"    To:     {tx['recipient']}")
        print(f"    Amount: {tx['amount']}")
        print(f"    Fee:    {tx['fee']}")
        print(f"    Nonce:  {tx['nonce']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Blockchain PZ1 — CLI Block Explorer"
    )

    parser.add_argument(
        "--port",
        type=int,
        choices=[8001, 8002, 8003],
        default=8001,
        help="Port of the blockchain node",
    )

    args = parser.parse_args()

    base_url = f"http://127.0.0.1:{args.port}"

    try:
        health = get_json(f"{base_url}/health")
        chain = get_json(f"{base_url}/chain")
        mempool = get_json(f"{base_url}/mempool")
        peers = get_json(f"{base_url}/peers")

    except (
        urllib.error.URLError,
        TimeoutError,
        ValueError,
    ) as exc:
        print(f"ERROR: Cannot access blockchain node: {exc}")
        raise SystemExit(1) from exc

    print()
    print("BLOCKCHAIN PZ1 — BLOCK EXPLORER")
    print("=" * 65)

    print(f"Node:            {base_url}")
    print(f"Height:          {health['height']}")
    print(f"Blockchain valid:{health['valid']}")
    print(f"Cumulative work: {health['cumulative_work']}")
    print(f"Connected peers: {peers['count']}")
    print(f"Pending txs:     {mempool['count']}")

    print()
    print("BLOCK HISTORY")
    print("=" * 65)

    for block in chain["blocks"]:
        show_block(block)

    print("-" * 65)
    print("RESULT: EXPLORER COMPLETED")


if __name__ == "__main__":
    main()
