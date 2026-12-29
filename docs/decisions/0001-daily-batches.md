# 1. Daily batches instead of streaming

**Decision.** Fetch closing prices once per trading day.

**Why.** Every question this project answers needs one price a day. An earlier prototype polled
quotes every five seconds into Kafka, which added three services and answered nothing extra.

**Cost.** No intraday view.

**Revisit if** a question needs prices during the trading day, such as intraday alerts.
