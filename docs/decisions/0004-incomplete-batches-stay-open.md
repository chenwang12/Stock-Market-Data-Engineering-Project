# 4. Incomplete batches stay open

**Decision.** If any ticker is missing, the batch is not sealed. The pipeline retries, then sends
one email, then tries again the next morning.

**Why.** "Sealed" can then always mean "complete", so later steps need no special cases. A ticker
counts as missing until its response includes the trading day itself, which also covers prices
that are not published yet.

**Cost.** One failing ticker holds back that day for every ticker. The next batch covers the last
10 trading days, so the gap closes when that batch completes.

**Revisit if** tickers fail often enough to delay the daily update.
