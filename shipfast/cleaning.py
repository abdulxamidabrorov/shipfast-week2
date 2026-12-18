"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import (
    normalize_phone,
    parse_amount,
    parse_date,
    parse_datetime,
    parse_weight,
)

CLEAN_COLUMNS = [
    "shipment_id",
    "customer_phone",
    "carrier_code",
    "origin_city",
    "dest_city",
    "created_at",
    "promised_date",
    "weight_kg",
    "cost",
    "currency",
    "status",
    "updated_at",
]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    d = pathlib.Path(data_dir)

    carriers = json.loads(
        (d / "carriers.json").read_text(encoding="utf-8")
    )["carriers"]

    cities = json.loads(
        (d / "cities.json").read_text(encoding="utf-8")
    )

    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
    )


def clean_shipments(
    raw: pd.DataFrame,
    carriers: list[dict],
    cities: dict,
) -> tuple[pd.DataFrame, pd.DataFrame]:

    clean_rows = []
    reject_rows = []
    latest = {}

    # 1. Valid carrier codes

    valid_carriers = {
        carrier["code"].strip().upper()
        for carrier in carriers
    }

    # 2. City aliases

    city_lookup = {}

    for canonical, aliases in cities.items():

        city_lookup[canonical.strip().casefold()] = canonical

        for alias in aliases:
            city_lookup[alias.strip().casefold()] = canonical

    valid_statuses = {
        "created",
        "in_transit",
        "delivered",
        "cancelled",
        "lost",
    }

    def reject(row_number, shipment_id, reason):
        reject_rows.append({
            "row": row_number,
            "shipment_id": shipment_id,
            "reason": reason,
        })

    # 3. Missing ID and deduplication

    for row_number, row in enumerate(
        raw.to_dict("records"), start=1
    ):

        shipment_id = row["shipment_id"].strip()

        if not shipment_id:
            reject(row_number, "", "MISSING_ID")
            continue

        updated_at = parse_datetime(row["updated_at"])

        previous = latest.get(shipment_id)

        if previous is None or updated_at >= previous[0]:

            latest[shipment_id] = (
                updated_at,
                row_number,
                row,
            )

    # 4. Validate latest versions

    for shipment_id, item in latest.items():

        updated_at, row_number, row = item

        # BAD_DATE

        try:
            created_at = parse_datetime(row["created_at"])
            promised_date = parse_date(row["promised_date"])

            if created_at is None:
                raise ValueError("Missing created_at")

        except ValueError:
            reject(row_number, shipment_id, "BAD_DATE")
            continue

        # BAD_WEIGHT

        try:
            weight = parse_weight(row["weight_kg"])

            if weight is None or weight <= 0:
                raise ValueError("Invalid weight")

        except ValueError:
            reject(row_number, shipment_id, "BAD_WEIGHT")
            continue

        # BAD_COST

        try:
            cost = parse_amount(row["cost"])

            if cost is None or cost <= 0:
                raise ValueError("Invalid cost")

        except ValueError:
            reject(row_number, shipment_id, "BAD_COST")
            continue

        # UNKNOWN_CARRIER

        carrier_code = row["carrier_code"].strip().upper()

        if carrier_code not in valid_carriers:
            reject(row_number, shipment_id, "UNKNOWN_CARRIER")
            continue

        # UNKNOWN_CITY

        origin_city = city_lookup.get(
            row["origin_city"].strip().casefold()
        )

        dest_city = city_lookup.get(
            row["dest_city"].strip().casefold()
        )

        if origin_city is None or dest_city is None:
            reject(row_number, shipment_id, "UNKNOWN_CITY")
            continue

        # BAD_STATUS

        status = (
            row["status"]
            .strip()
            .lower()
            .replace("-", "_")
            .replace(" ", "_")
        )

        if status == "canceled":
            status = "cancelled"

        if status not in valid_statuses:
            reject(row_number, shipment_id, "BAD_STATUS")
            continue

        # 5. Append valid shipment

        clean_rows.append({
            "shipment_id": shipment_id,
            "customer_phone": normalize_phone(
                row["customer_phone"]
            ),
            "carrier_code": carrier_code,
            "origin_city": origin_city,
            "dest_city": dest_city,
            "created_at": created_at,
            "promised_date": promised_date,
            "weight_kg": weight,
            "cost": cost,
            "currency": row["currency"].strip().upper(),
            "status": status,
            "updated_at": updated_at,
        })

    # 6. Create DataFrames

    clean = pd.DataFrame(
        clean_rows,
        columns=CLEAN_COLUMNS,
        dtype=object,
    )

    rejects = pd.DataFrame(
        reject_rows,
        columns=["row", "shipment_id", "reason"],
    )

    rejects["row"] = rejects["row"].astype(int)

    # 7. Sort results

    clean = clean.sort_values(
        "shipment_id"
    ).reset_index(drop=True)

    rejects = rejects.sort_values(
        "row"
    ).reset_index(drop=True)

    return clean, rejects