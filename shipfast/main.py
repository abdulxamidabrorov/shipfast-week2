"""T10: ShipFast ETL pipeline."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import time

import pandas as pd

from .cleaning import (
    load_reference,
    read_shipments,
    clean_shipments,
)

from .events import (
    read_events,
    delivery_metrics,
)

from .api import ApiClient
from .report import carrier_report
from .load import load_shipments


def format_value(value, decimals=None):

    if pd.isna(value):
        return ""

    if decimals is not None:
        return f"{value:.{decimals}f}"

    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")

    if isinstance(value, dt.date):
        return value.strftime("%Y-%m-%d")

    return str(value)


def write_clean_csv(clean, path):

    output = clean.copy()

    for column in ("created_at", "updated_at", "promised_date"):

        output[column] = output[column].map(
            format_value
        )

    output["weight_kg"] = output["weight_kg"].map(
        lambda value: format_value(value, 3)
    )

    output["cost"] = output["cost"].map(
        lambda value: format_value(value, 2)
    )

    output.to_csv(
        path,
        index=False,
        encoding="utf-8",
        na_rep="",
    )


def write_metrics_csv(metrics, path):

    output = metrics.copy()

    output["delivered_at"] = output["delivered_at"].map(
        format_value
    )

    output["transit_hours"] = output["transit_hours"].map(
        lambda value: format_value(value, 2)
    )

    output["on_time"] = output["on_time"].map(
        lambda value: (
            "" if pd.isna(value)
            else "true" if value
            else "false"
        )
    )

    output.to_csv(
        path,
        index=False,
        encoding="utf-8",
        na_rep="",
    )


def write_report_csv(report, path):

    output = report.copy()

    formats = {
        "on_time_rate": 4,
        "avg_transit_hours": 2,
        "revenue_usd": 2,
    }

    for column, decimals in formats.items():

        output[column] = output[column].map(
            lambda value: format_value(value, decimals)
        )

    output.to_csv(
        path,
        index=False,
        encoding="utf-8",
        na_rep="",
    )


def main():

    start = time.perf_counter()

    # 1. Command-line arguments

    parser = argparse.ArgumentParser(
        description="ShipFast ETL Pipeline"
    )

    parser.add_argument("--data", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--api-url", required=True)
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--dsn", default=None)

    args = parser.parse_args()

    data_dir = pathlib.Path(args.data)
    out_dir = pathlib.Path(args.out)

    out_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("=" * 50)
    print("SHIPFAST ETL PIPELINE")
    print("=" * 50)

    # 2. Extract and clean shipments

    print("[1/7] Reading and cleaning shipments...")

    carriers, cities = load_reference(data_dir)

    raw = read_shipments(
        data_dir / "shipments.csv"
    )

    clean, rejects = clean_shipments(
        raw,
        carriers,
        cities,
    )

    print("Rows read:", len(raw))
    print("Clean:", len(clean))
    print("Rejected:", len(rejects))

    # 3. Read events

    print("\n[2/7] Processing tracking events...")

    events, event_stats = read_events(
        data_dir / "events"
    )

    print("Valid events:", len(events))

    # 4. Delivery metrics

    print("\n[3/7] Calculating delivery metrics...")

    metrics = delivery_metrics(
        clean,
        events,
    )

    print("Metrics rows:", len(metrics))

    # 5. API and carrier report

    print("\n[4/7] Building carrier report...")

    client = ApiClient(
        args.api_url,
        args.api_key,
    )

    report = carrier_report(
        clean,
        metrics,
        carriers,
        client.get_rate,
    )

    print("Carrier report rows:", len(report))

    # 6. Download customers

    print("\n[5/7] Downloading customers...")

    customers = client.get_all_customers()

    print("Customers:", len(customers))

    # 7. Optional PostgreSQL load

    print("\n[6/7] PostgreSQL loading...")

    if args.dsn:

        load_shipments(
            clean,
            args.dsn,
        )

        print("Database load completed.")

    else:

        print("Skipped: no DSN provided.")

    # 8. Write CSV files

    print("\n[7/7] Writing output files...")

    write_clean_csv(
        clean,
        out_dir / "clean_shipments.csv",
    )

    rejects.to_csv(
        out_dir / "rejects.csv",
        index=False,
        encoding="utf-8",
        na_rep="",
    )

    write_metrics_csv(
        metrics,
        out_dir / "delivery_metrics.csv",
    )

    write_report_csv(
        report,
        out_dir / "carrier_report.csv",
    )

    # 9. Build summary JSON

    rejects_by_reason = {
        str(reason): int(count)
        for reason, count
        in rejects["reason"].value_counts().items()
    }

    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": rejects_by_reason,
        "events": event_stats,
        "customers": len(customers),
    }

    (out_dir / "summary.json").write_text(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    print("\nSummary:")
    print(json.dumps(summary, indent=2))

    print(
        "\nExecution time:",
        round(time.perf_counter() - start, 2),
        "seconds",
    )

    print("\nPIPELINE COMPLETED SUCCESSFULLY")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())