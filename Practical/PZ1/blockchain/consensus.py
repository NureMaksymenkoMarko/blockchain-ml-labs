
from blockchain.block import Block
from blockchain.chain import Blockchain
from blockchain.transaction import Transaction


def cumulative_work(blocks: list[Block]) -> int:
    """
    Calculate total Proof-of-Work weight.

    Every additional hexadecimal zero increases expected
    hashing work by a factor of 16.
    """
    return sum(16 ** block.difficulty for block in blocks[1:])


def adopt_chain(
    local: Blockchain,
    candidate_blocks: list[Block],
) -> bool:
    """
    Adopt a valid chain only when it has more cumulative work.

    Requeue transactions from orphaned blocks when they
    are still valid on the new chain.
    """
    if not local.validate_chain():
        raise ValueError("LOCAL_CHAIN_INVALID")

    if not candidate_blocks:
        raise ValueError("EMPTY_CANDIDATE_CHAIN")

    # Validate independently before changing local state.
    local._replay(candidate_blocks)

    current_work = cumulative_work(local.chain)
    candidate_work = cumulative_work(candidate_blocks)

    if candidate_work <= current_work:
        return False

    old_confirmed_transactions: list[Transaction] = []

    for block in local.chain[1:]:
        old_confirmed_transactions.extend(
            block.transactions[1:]
        )

    old_pending_transactions = local.mempool.get_transactions()

    # All transaction IDs confirmed on the winning branch.
    _, _, new_confirmed = local._replay(candidate_blocks)

    # Install the validated winning branch.
    local.chain = list(candidate_blocks)
    local.accepted_hashes = [
        block.hash for block in candidate_blocks
    ]

    local.mempool.clear()

    # Reconsider orphaned transactions and previously
    # pending transactions in nonce order.
    candidates = (
        old_confirmed_transactions + old_pending_transactions
    )

    candidates.sort(
        key=lambda tx: (tx.sender, tx.nonce)
    )

    seen = set()

    for tx in candidates:
        if tx.txid in new_confirmed or tx.txid in seen:
            continue

        seen.add(tx.txid)

        try:
            local.mempool.add(tx)
        except ValueError:
            # A transaction may no longer be valid because
            # its balance or nonce changed after reorganization.
            continue

    return True
