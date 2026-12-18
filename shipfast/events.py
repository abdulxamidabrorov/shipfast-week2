"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations
import json
import pathlib
import pandas as pd

from .parsing import parse_datetime



def read_events(folder) -> tuple[pd.DataFrame, dict]:

    rows = []
    seen = set()

    columns = [
        "event_id",
        "shipment_id",
        "type",
        "ts",
    ]

    stats = {
        "files": 0,
        "lines": 0,
        "bad_lines": 0,
        "duplicates": 0,
        "events": 0,
    }

    # 1. Find JSONL files

    files = sorted(
        path for path in pathlib.Path(folder).glob("*.jsonl")
        if path.is_file()
    )

    stats["files"] = len(files)

    # 2. Read files line by line

    for path in files:

        with path.open("r", encoding="utf-8") as file:

            for line in file:

                if not line.strip():
                    continue

                stats["lines"] += 1

                # 3. Validate JSON

                try:
                    event = json.loads(line)

                except json.JSONDecodeError:
                    stats["bad_lines"] += 1
                    continue

                if not isinstance(event, dict):
                    stats["bad_lines"] += 1
                    continue

                # 4. Validate required fields

                if any(
                    field not in event
                    or event[field] is None
                    or not str(event[field]).strip()
                    for field in columns
                ):
                    stats["bad_lines"] += 1
                    continue

                if not all(
                    isinstance(event[field], str)
                    for field in ("event_id", "shipment_id", "type")
                ):
                    stats["bad_lines"] += 1
                    continue

                # 5. Parse timestamp

                try:
                    ts = parse_datetime(event["ts"])

                    if ts is None:
                        raise ValueError("Empty timestamp")

                except ValueError:
                    stats["bad_lines"] += 1
                    continue

                # 6. Remove duplicates

                event_id = event["event_id"]

                if event_id in seen:
                    stats["duplicates"] += 1
                    continue

                seen.add(event_id)

                # 7. Save valid event

                rows.append({
                    "event_id": event_id,
                    "shipment_id": event["shipment_id"],
                    "type": event["type"],
                    "ts": ts,
                })

    # 8. Create and sort DataFrame

    events = pd.DataFrame(
        rows,
        columns=columns,
        dtype=object,
    )

    events = events.sort_values(
        ["ts", "event_id"]
    ).reset_index(drop=True)

    stats["events"] = len(events)

    return events, stats

def delivery_metrics(
    clean: pd.DataFrame,
    events: pd.DataFrame,
) -> pd.DataFrame:

    # 1. Group delivered events by shipment

    delivered_events = {}

    for event in events.itertuples(index=False):

        if event.type != "delivered":
            continue

        delivered_events.setdefault(
            event.shipment_id, []
        ).append(event.ts)

    # 2. Calculate delivery metrics

    rows = []

    for shipment in clean.itertuples(index=False):

        shipment_id = shipment.shipment_id
        created_at = shipment.created_at
        promised_date = shipment.promised_date

        delivered_at = None
        transit_hours = None
        on_time = None

        # Cancelled shipments cannot be delivered

        if shipment.status != "cancelled":

            candidates = delivered_events.get(
                shipment_id, []
            )

            # Ignore events before shipment creation

            valid_events = [
                ts for ts in candidates
                if ts >= created_at
            ]

            # Find earliest valid delivered event

            if valid_events:
                delivered_at = min(valid_events)

        # 3. Calculate transit hours

        if delivered_at is not None:

            transit_hours = round(
                (
                    delivered_at - created_at
                ).total_seconds() / 3600,
                2,
            )

            # 4. Check promised delivery date

            if pd.notna(promised_date):

                on_time = (
                    delivered_at.date()
                    <= promised_date
                )

        # 5. Save metrics

        rows.append({
            "shipment_id": shipment_id,
            "delivered_at": delivered_at,
            "transit_hours": transit_hours,
            "on_time": on_time,
        })

    # 6. Create final DataFrame

    metrics = pd.DataFrame(
        rows,
        columns=[
            "shipment_id",
            "delivered_at",
            "transit_hours",
            "on_time",
        ],
        dtype=object,
    )

    return metrics.sort_values(
        "shipment_id"
    ).reset_index(drop=True)
