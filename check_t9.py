import time
import psycopg

from shipfast.cleaning import (
    load_reference,
    read_shipments,
    clean_shipments,
)

from shipfast.load import load_shipments


DSN = (
    "postgresql://shipfast:shipfast"
    "@127.0.0.1:5433/shipfast"
)

start = time.perf_counter()

carriers, cities = load_reference("data")

raw = read_shipments("data/shipments.csv")

clean, rejects = clean_shipments(
    raw, carriers, cities
)


def get_count():

    with psycopg.connect(DSN) as conn:

        with conn.cursor() as cur:

            cur.execute("""
                SELECT COUNT(*)
                FROM shipfast.shipments
            """)

            return cur.fetchone()[0]


print("=" * 50)
print("T9 - POSTGRESQL LOADING RESULTS")
print("=" * 50)

print("Clean rows:", len(clean))

# Test 1: First load

print("\nStarting first load...")

load_shipments(clean, DSN)

count1 = get_count()

print("First load rows:", count1)

assert count1 == len(clean)

print("FIRST LOAD PASSED")

# Test 2: Second load

print("\nStarting second load...")

load_shipments(clean, DSN)

count2 = get_count()

print("Second load rows:", count2)

assert count1 == count2

print("IDEMPOTENCY COUNT PASSED")

# Test 3: Duplicate check

with psycopg.connect(DSN) as conn:

    with conn.cursor() as cur:

        cur.execute("""
            SELECT COUNT(*) - COUNT(DISTINCT shipment_id)
            FROM shipfast.shipments
        """)

        duplicates = cur.fetchone()[0]

        print("\nDuplicate IDs:", duplicates)

        assert duplicates == 0

        print("DUPLICATE CHECK PASSED")

        # Test 4: Database sample

        cur.execute("""
            SELECT
                shipment_id,
                carrier_code,
                cost,
                currency,
                status
            FROM shipfast.shipments
            ORDER BY shipment_id
            LIMIT 5
        """)

        print("\nDatabase sample:")

        for row in cur.fetchall():
            print(row)


print(
    "\nExecution time:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

print("\nT9 PASSED")