import time

from shipfast.cleaning import (
    load_reference,
    read_shipments,
    clean_shipments,
)

from shipfast.events import (
    read_events,
    delivery_metrics,
)

start = time.perf_counter()

carriers, cities = load_reference("data")

raw = read_shipments("data/shipments.csv")

clean, rejects = clean_shipments(
    raw, carriers, cities
)

events, stats = read_events("data/events")

metrics = delivery_metrics(clean, events)

delivered = metrics["delivered_at"].notna()

print("=" * 45)
print("T6 - DELIVERY METRICS RESULTS")
print("=" * 45)

print("Clean shipments:", len(clean))
print("Metrics rows:", len(metrics))

print("Delivered:", delivered.sum())
print("Not delivered:", (~delivered).sum())

print(
    "On time:",
    metrics["on_time"].eq(True).sum()
)

print(
    "Late:",
    metrics["on_time"].eq(False).sum()
)

print(
    "Unknown on-time:",
    metrics["on_time"].isna().sum()
)

print(
    "Average transit hours:",
    round(
        metrics.loc[
            delivered, "transit_hours"
        ].astype(float).mean(),
        2,
    )
)

print("\nMetrics sample:")
print(metrics.head(10).to_string(index=False))

# Validation

assert len(metrics) == len(clean)
assert len(metrics) == 28068
assert metrics["shipment_id"].is_unique
assert metrics["shipment_id"].is_monotonic_increasing

assert list(metrics.columns) == [
    "shipment_id",
    "delivered_at",
    "transit_hours",
    "on_time",
]

assert all(
    hours >= 0
    for hours in metrics["transit_hours"].dropna()
)

cancelled_ids = set(
    clean.loc[
        clean["status"] == "cancelled",
        "shipment_id",
    ]
)

cancelled_metrics = metrics[
    metrics["shipment_id"].isin(cancelled_ids)
]

assert cancelled_metrics["delivered_at"].isna().all()

assert metrics.loc[
    ~delivered, "transit_hours"
].isna().all()

assert metrics.loc[
    ~delivered, "on_time"
].isna().all()

print(
    "\nExecution time:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

print("\nT6 PASSED")