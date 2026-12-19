import time
import json

from shipfast.events import read_events

start = time.perf_counter()

events, stats = read_events("data/events")

print("=" * 45)
print("T5 - EVENT PROCESSING RESULTS")
print("=" * 45)

print(json.dumps(stats, indent=4))

print("\nEvent types:")
print(events["type"].value_counts())

print("\nDuplicate event IDs:")
print(events["event_id"].duplicated().sum())

print("\nEvents sample:")
print(events.head().to_string(index=False))

print(
    "\nExecution time:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

assert stats["events"] == len(events)

assert stats["lines"] == (
    stats["bad_lines"]
    + stats["duplicates"]
    + stats["events"]
)

assert events["event_id"].is_unique

assert events["ts"].is_monotonic_increasing

assert list(events.columns) == [
    "event_id",
    "shipment_id",
    "type",
    "ts",
]

assert all(
    ts.tzinfo is None
    for ts in events["ts"]
)

print("\nT5 PASSED")