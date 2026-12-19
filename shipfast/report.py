"""T8: carrier performance report."""
from __future__ import annotations

import pandas as pd


def carrier_report(
    clean,
    metrics,
    carriers,
    get_rate,
) -> pd.DataFrame:

    columns = [
        "carrier_code",
        "carrier_name",
        "shipments",
        "delivered",
        "on_time_rate",
        "avg_transit_hours",
        "revenue_usd",
    ]

    # 1. Exclude cancelled shipments

    active = clean[
        clean["status"] != "cancelled"
    ].copy()

    # 2. Join shipments with delivery metrics

    merged = active.merge(
        metrics,
        on="shipment_id",
        how="left",
    )

    rows = []

    # 3. Calculate metrics for every carrier

    for carrier in carriers:

        code = carrier["code"]
        name = carrier["name"]

        group = merged[
            merged["carrier_code"] == code
        ]

        shipments = len(group)

        # Delivered shipments

        delivered_group = group[
            group["delivered_at"].notna()
        ]

        delivered = len(delivered_group)

        # On-time delivery rate

        known_on_time = group["on_time"].dropna()

        if len(known_on_time) > 0:

            on_time_rate = round(
                float(known_on_time.mean()),
                4,
            )

        else:
            on_time_rate = None

        # Average transit hours

        hours = delivered_group[
            "transit_hours"
        ].dropna()

        if len(hours) > 0:

            avg_transit_hours = round(
                float(hours.mean()),
                2,
            )

        else:
            avg_transit_hours = None

        # Revenue in USD

        revenue_usd = 0.0

        for shipment in group.itertuples(index=False):

            rate = get_rate(
                shipment.created_at.date(),
                shipment.currency,
            )

            revenue_usd += (
                float(shipment.cost) / rate
            )

        # Save carrier report row

        rows.append({
            "carrier_code": code,
            "carrier_name": name,
            "shipments": shipments,
            "delivered": delivered,
            "on_time_rate": on_time_rate,
            "avg_transit_hours": avg_transit_hours,
            "revenue_usd": round(revenue_usd, 2),
        })

    # 4. Create final report

    report = pd.DataFrame(
        rows,
        columns=columns,
        dtype=object,
    )

    return report.sort_values(
        "carrier_code"
    ).reset_index(drop=True)