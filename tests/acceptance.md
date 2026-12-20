# План тестів ЛР2–4 (не виконані у ЛР1)
- deposit: positive and zero; balance isolation.
- requestWithdraw/withdraw: lock, time <2h rejected, min balance, reentrancy.
- EIP-712: incorrect signer, different chainId, wrong contract, altered fields; expiry.
- replay: duplicate id same/other batch; atomic rollback on invalid item; limit length 50.
- proposePrice: only oracle; +/-10%; out-of-range; repeated epoch; late proposal.
- quote: historical checkpoint; 100 settled calls, 30 days, capped 10%; no rounding loss.
- allocations: shares sum 10000, 70/20/10 and wei residue, unauthorized allocate, claim reentrancy.
- end-to-end browser wallet (only test ETH), oracle → contract event, indexer reorg/restart.
- experiments: gas per receipt for 1/10/20/50, latency p95, compare fixed and learned price on identical latent clients.
