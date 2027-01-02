# 2. The manifest is written last

**Decision.** A batch is a folder of snapshots. Its manifest is written only after every expected
snapshot has landed, and that write seals the batch.

**Why.** Object storage cannot save many files in one all-or-nothing step. With one marker written
at the end, a folder without a manifest is unfinished, even if the process crashed. A status of
"in progress" written at the start could be left behind and become wrong.

**Cost.** Finding unfinished batches means looking for folders without a manifest.

**Also stored.** `request.json` is written when a batch opens. It fixes the tickers and dates the
batch needs, so a retry asks for the same things even if the watchlist has changed. It is a record
of the request, not a status.
