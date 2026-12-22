export function createIndexer(provider, deployment, Interface) {
  const contracts = [
    ["Token", deployment.token, deployment.abis.token],
    ["Registry", deployment.registry, deployment.abis.registry],
    ["Escrow", deployment.escrow, deployment.abis.escrow]
  ];

  const sources = new Map(contracts.map(([name, address, abi]) => [
    address.toLowerCase(),
    { name, iface: new Interface(abi) }
  ]));

  const indexed = new Map();
  let cursor = deployment.deploymentBlock;
  let running = null;

  async function scan() {
    const latest = await provider.getBlockNumber();

    if (cursor > latest + 1) {
      indexed.clear();
      cursor = deployment.deploymentBlock;
    }

    // Повторне читання останніх блоків враховує короткі реорганізації.
    const start = Math.max(deployment.deploymentBlock, cursor - 12);

    for (const [key, item] of indexed) {
      if (item.block >= start) indexed.delete(key);
    }

    for (let from = start; from <= latest; from += 1000) {
      const logs = await provider.getLogs({
        address: contracts.map(item => item[1]),
        fromBlock: from,
        toBlock: Math.min(from + 999, latest)
      });

      for (const log of logs) {
        const source = sources.get(log.address.toLowerCase());
        const parsed = source?.iface.parseLog(log);

        if (!parsed) continue;

        indexed.set(`${log.transactionHash}:${log.index}`, {
          contract: source.name,
          event: parsed.name,
          block: log.blockNumber,
          index: log.index,
          tx: log.transactionHash,
          args: parsed.fragment.inputs.map((input, i) => ({
            name: input.name,
            value: String(parsed.args[i])
          }))
        });
      }
    }

    cursor = latest + 1;

    return {
      chainId: deployment.chainId,
      indexedBlock: latest,
      events: [...indexed.values()].sort(
        (a, b) => b.block - a.block || b.index - a.index
      ).slice(0, 100)
    };
  }

  return {
    sync() {
      if (!running) {
        running = scan().finally(() => { running = null; });
      }
      return running;
    }
  };
}
