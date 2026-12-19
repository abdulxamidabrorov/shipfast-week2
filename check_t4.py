import time

from shipfast.cleaning import (
    load_reference,
    read_shipments,
    clean_shipments,
)

start = time.perf_counter()

carriers, cities = load_reference("data")

raw = read_shipments("data/shipments.csv")

clean, rejects = clean_shipments(
    raw, carriers, cities
)

print("=" * 45)
print("T4 - DATA CLEANING RESULTS")
print("=" * 45)

print("Raw rows:", len(raw))
print("Clean rows:", len(clean))
print("Rejected rows:", len(rejects))

print(
    "Older versions:",
    len(raw) - len(clean) - len(rejects)
)

print(
    "Duplicate IDs:",
    clean["shipment_id"].duplicated().sum()
)

print("\nRejects by reason:")
print(rejects["reason"].value_counts())

print("\nClean sample:")
print(clean.head().to_string(index=False))

print(
    "\nExecution time:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

assert len(raw) == 35680
assert len(clean) == 28068
assert len(rejects) == 1970
assert clean["shipment_id"].is_unique

print("\nT4 PASSED")