import datetime as dt
from decimal import Decimal

import pandas as pd
import psycopg

from shipfast.load import load_shipments

DSN = "postgresql://shipfast:shipfast@127.0.0.1:5433/shipfast"

test_id = "TEST-UPSERT-001"

base = {
    "shipment_id": test_id,
    "customer_phone": None,
    "carrier_code": "SWF",
    "origin_city": "Tashkent",
    "dest_city": "Samarkand",
    "created_at": dt.datetime(2026, 11, 1),
    "promised_date": None,
    "weight_kg": 1.5,
    "cost": Decimal("10000.00"),
    "currency": "UZS",
    "status": "created",
    "updated_at": dt.datetime(2026, 11, 5),
}


def get_cost():
    with psycopg.connect(DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cost
                FROM shipfast.shipments
                WHERE shipment_id = %s
                """,
                (test_id,),
            )
            return cur.fetchone()[0]


def cleanup():
    with psycopg.connect(DSN) as conn:
        conn.execute(
            """
            DELETE FROM shipfast.shipments
            WHERE shipment_id = %s
            """,
            (test_id,),
        )


cleanup()

try:
    load_shipments(pd.DataFrame([base]), DSN)
    assert get_cost() == Decimal("10000.00")
    print("INSERT PASSED")

    older = {
        **base,
        "cost": Decimal("5000.00"),
        "updated_at": dt.datetime(2026, 11, 4),
    }

    load_shipments(pd.DataFrame([older]), DSN)
    assert get_cost() == Decimal("10000.00")
    print("OLDER VERSION PASSED")

    equal = {
        **base,
        "cost": Decimal("15000.00"),
    }

    load_shipments(pd.DataFrame([equal]), DSN)
    assert get_cost() == Decimal("10000.00")
    print("EQUAL VERSION PASSED")

    newer = {
        **base,
        "cost": Decimal("20000.00"),
        "updated_at": dt.datetime(2026, 11, 6),
    }

    load_shipments(pd.DataFrame([newer]), DSN)
    assert get_cost() == Decimal("20000.00")
    print("NEWER VERSION PASSED")

finally:
    cleanup()

print("UPSERT ALL TESTS PASSED")