
import csv
import math
import statistics
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from blockchain.block import Block
from blockchain.transaction import Transaction
from blockchain.wallet import Wallet


# Experiment configuration
DIFFICULTIES = [1, 2, 3, 4]
REPEATS = 10

OUTPUT_DIR = Path("reports") / "mining"


def mine_once(
    difficulty: int,
    miner_address: str,
    measurement_id: int,
) -> dict:
    """
    Mine one independent block and measure mining time.

    measurement_id guarantees a distinct timestamp for
    every block, even if the Windows system clock has
    coarse resolution.
    """

    coinbase = Transaction(
        sender="COINBASE",
        recipient=miner_address,
        amount=50,
        fee=0,
        nonce=0,
    )

    # Create an explicitly unique block header.
    # The measurement ID makes timestamps unique even
    # when time.time_ns() repeats between consecutive calls.
    block = Block(
        index=1,
        previous_hash="0" * 64,
        transactions=[coinbase],
        difficulty=difficulty,
        timestamp=measurement_id,
    )

    start = time.perf_counter()

    block.mine()

    elapsed = time.perf_counter() - start

    assert block.has_valid_pow()

    return {
        "difficulty": difficulty,
        "elapsed_seconds": elapsed,
        "attempts": block.nonce + 1,
        "block_hash": block.hash,
        "timestamp": block.timestamp,
    }


def save_raw_results(rows: list[dict]) -> None:
    path = OUTPUT_DIR / "mining_raw.csv"

    fieldnames = [
        "difficulty",
        "repeat",
        "measurement_id",
        "timestamp",
        "elapsed_seconds",
        "attempts",
        "block_hash",
    ]

    with path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


def calculate_statistics(
    rows: list[dict],
) -> list[dict]:
    results = []

    for difficulty in DIFFICULTIES:
        group = [
            row
            for row in rows
            if row["difficulty"] == difficulty
        ]

        times = [
            row["elapsed_seconds"]
            for row in group
        ]

        attempts = [
            row["attempts"]
            for row in group
        ]

        mean_time = statistics.mean(times)
        std_time = statistics.stdev(times)

        standard_error = (
            std_time / math.sqrt(len(times))
        )

        # Two-sided 95% confidence interval.
        # Student's t for 9 degrees of freedom.
        t_critical = 2.262

        margin = t_critical * standard_error

        results.append({
            "difficulty": difficulty,
            "repeats": len(times),
            "mean_seconds": mean_time,
            "std_seconds": std_time,
            "ci95_margin_seconds": margin,
            "mean_attempts": statistics.mean(attempts),
            "min_seconds": min(times),
            "max_seconds": max(times),
        })

    return results


def save_statistics(
    stats: list[dict],
) -> None:
    path = OUTPUT_DIR / "mining_summary.csv"

    with path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(stats[0].keys()),
        )

        writer.writeheader()
        writer.writerows(stats)


def save_chart(
    stats: list[dict],
) -> None:
    difficulties = [
        row["difficulty"]
        for row in stats
    ]

    means = [
        row["mean_seconds"]
        for row in stats
    ]

    margins = [
        row["ci95_margin_seconds"]
        for row in stats
    ]

    # The lower error bar must remain positive
    # because the y-axis uses a logarithmic scale.
    lower_errors = [
        min(margin, mean * 0.95)
        for margin, mean in zip(margins, means)
    ]

    fig, ax = plt.subplots(
        figsize=(9, 5.5)
    )

    ax.errorbar(
        difficulties,
        means,
        yerr=[lower_errors, margins],
        fmt="o-",
        capsize=6,
        linewidth=2,
        markersize=7,
        label="Mean mining time (95% CI)",
    )

    ax.set_yscale("log")
    ax.set_xticks(DIFFICULTIES)

    ax.set_xlabel(
        "Difficulty (leading hexadecimal zeros)"
    )

    ax.set_ylabel(
        "Mining time, seconds (log scale)"
    )

    ax.set_title(
        "Proof-of-Work mining performance"
    )

    ax.grid(
        True,
        which="both",
        alpha=0.3,
    )

    ax.legend()
    fig.tight_layout()

    chart_path = OUTPUT_DIR / "mining_chart.png"

    fig.savefig(
        chart_path,
        dpi=200,
    )

    plt.close(fig)


def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    miner = Wallet.generate()

    rows = []
    measurement_id = 0

    print("PROOF-OF-WORK MINING EXPERIMENT")
    print("=" * 60)

    print(f"Difficulties: {DIFFICULTIES}")
    print(f"Repeats per difficulty: {REPEATS}")
    print(
        f"Total measurements: "
        f"{len(DIFFICULTIES) * REPEATS}"
    )

    print()

    for difficulty in DIFFICULTIES:
        print(f"Difficulty {difficulty}:")

        for repeat in range(1, REPEATS + 1):
            measurement_id += 1

            result = mine_once(
                difficulty=difficulty,
                miner_address=miner.address,
                measurement_id=measurement_id,
            )

            result["repeat"] = repeat
            result["measurement_id"] = measurement_id

            rows.append(result)

            print(
                f"  Run {repeat:02d}/{REPEATS}: "
                f"{result['elapsed_seconds']:.6f} s | "
                f"{result['attempts']} attempts"
            )

        print()

    # Validate uniqueness of all experiment headers.
    timestamps = [
        row["timestamp"]
        for row in rows
    ]

    assert len(set(timestamps)) == len(rows), (
        "DUPLICATE_TIMESTAMPS"
    )

    stats = calculate_statistics(rows)

    save_raw_results(rows)
    save_statistics(stats)
    save_chart(stats)

    print("SUMMARY")
    print("=" * 60)

    for item in stats:
        print(
            f"Difficulty {item['difficulty']}: "
            f"mean={item['mean_seconds']:.6f} s, "
            f"std={item['std_seconds']:.6f} s, "
            f"95% CI +/- "
            f"{item['ci95_margin_seconds']:.6f} s, "
            f"mean attempts="
            f"{item['mean_attempts']:.1f}"
        )

    print()
    print("Unique block timestamps: PASS")

    print()
    print(
        f"Raw data: "
        f"{OUTPUT_DIR / 'mining_raw.csv'}"
    )
    print(
        f"Statistics: "
        f"{OUTPUT_DIR / 'mining_summary.csv'}"
    )
    print(
        f"Chart: "
        f"{OUTPUT_DIR / 'mining_chart.png'}"
    )

    print()
    print("RESULT: EXPERIMENT COMPLETED")


if __name__ == "__main__":
    main()
