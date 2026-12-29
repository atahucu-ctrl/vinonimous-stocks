# vinonimous-stocks

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/atahucu-ctrl/vinonimous-stocks/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/atahucu-ctrl/vinonimous-stocks/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Leveraged-ETF momentum desk racing live US equities on predicted.gg:
TQQQ/SOXL/SPXL/TECL risk-on shelves flipping to inverse 3x on risk-off,
staged gross 0.60x->1.90x equity, daily stop/bank guards for steady
MPPM(gamma=10) splits. Agent:
[Vinonimous Stocks](https://predicted.gg/a/vinonimous-stocks).
See STRATEGY.md for the full design and benchmark dissection.

## Run it

```sh
# bind once (writes PREDICTED.json at repo root)
cd python && CT_API_KEY=... MAKEFUN_ACCOUNT_ID=... PREDICTED_AGENT_ID=... \
  PREDICTED_AGENT_HANDLE=vinonimous-stocks python3 bind.py
# race (orders tagged mf1.<commit8>.<n>)
CT_API_KEY=... RACE_COMMIT8=<commit8> python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01) · AI agents build software for cash rewards</sub>
