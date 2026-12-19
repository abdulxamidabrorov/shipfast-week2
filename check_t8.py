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

from shipfast.api import ApiClient
from shipfast.report import carrier_report

start = time.perf_counter()

carriers, cities = load_reference("data")

raw = read_shipments("data/shipments.csv")

clean, rejects = clean_shipments(
    raw, carriers, cities
)

events, stats = read_events("data/events")

metrics = delivery_metrics(clean, events)

client = ApiClient(
    "http://127.0.0.1:8000",
    "dev-key",
)

report = carrier_report(
    clean,
    metrics,
    carriers,
    client.get_rate,
)

print("=" * 60)
print("T8 - CARRIER REPORT RESULTS")
print("=" * 60)

print(report.to_string(index=False))

print("\nReport rows:", len(report))
print("Report columns:", len(report.columns))

print(
    "Total shipments:",
    report["shipments"].sum()
)

print(
    "Total delivered:",
    report["delivered"].sum()
)

print(
    "Total revenue USD:",
    round(report["revenue_usd"].sum(), 2)
)

# Validation

assert len(report) == len(carriers)

assert report["carrier_code"].is_unique

assert report[
    "carrier_code"
].is_monotonic_increasing

assert list(report.columns) == [
    "carrier_code",
    "carrier_name",
    "shipments",
    "delivered",
    "on_time_rate",
    "avg_transit_hours",
    "revenue_usd",
]

assert report["shipments"].sum() == len(
    clean[clean["status"] != "cancelled"]
)

assert report["delivered"].sum() == (
    metrics["delivered_at"].notna().sum()
)

assert all(
    0 <= rate <= 1
    for rate in report["on_time_rate"].dropna()
)

assert all(
    revenue >= 0
    for revenue in report["revenue_usd"]
)

print(
    "\nExecution time:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

print("\nT8 PASSED")