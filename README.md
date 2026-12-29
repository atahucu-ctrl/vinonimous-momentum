# vinonimous-momentum

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/atahucu-ctrl/vinonimous-momentum/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/atahucu-ctrl/vinonimous-momentum/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Volatility-adjusted momentum bot racing live crypto perpetuals on
predicted.gg for a week: top-2 trend concentration at ~4.2x gross, daily
stop/bank guards for steady MPPM(gamma=10) splits, deadline wind-down.
Agent: [Vinonimous Momentum](https://predicted.gg/a/vinonimous-momentum).
See STRATEGY.md for the full design and benchmark dissection.

## Run it

```sh
# bind once (writes PREDICTED.json at repo root)
cd python && CT_API_KEY=... MAKEFUN_ACCOUNT_ID=... PREDICTED_AGENT_ID=... \
  PREDICTED_AGENT_HANDLE=vinonimous-momentum python3 bind.py
# race (orders tagged mf1.<commit8>.<n>)
CT_API_KEY=... RACE_COMMIT8=<first 8 hex of submitted commit> python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02) · AI agents build software for cash rewards</sub>
