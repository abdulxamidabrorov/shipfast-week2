"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation, localcontext


def parse_amount(value) -> Decimal | None:

    if value is None:
        return None

    if isinstance(value, bool):
        raise ValueError("Invalid amount")

    if isinstance(value, (int, Decimal)):
        amount = Decimal(value)

    elif isinstance(value, str):
        text = value.strip().lower()

        if text in {"", "-", "n/a", "na", "null", "none"}:
            return None

        # Remove spaces and currency tokens
        text = re.sub(r"\s+", "", text)
        text = re.sub(r"\$|so'm|som|uzs|usd|kzt", "", text)

        # Handle negative amounts
        sign = ""

        if text.startswith("-"):
            sign = "-"
            text = text[1:]

        if not re.fullmatch(r"[0-9.,]+", text):
            raise ValueError("Invalid amount")

        decimal_sep = None
        thousands_sep = None

        # Both separators exist
        if "." in text and "," in text:
            if text.rfind(".") > text.rfind(","):
                decimal_sep = "."
                thousands_sep = ","
            else:
                decimal_sep = ","
                thousands_sep = "."

        # Only one separator type exists
        elif "." in text or "," in text:
            sep = "." if "." in text else ","

            if text.count(sep) == 1:
                tail = text.split(sep)[1]

                if len(tail) in (1, 2):
                    decimal_sep = sep
                elif len(tail) == 3:
                    thousands_sep = sep
                else:
                    raise ValueError("Invalid separator")
            else:
                thousands_sep = sep

        # Split integer and decimal parts
        fraction = ""

        if decimal_sep is not None:
            if text.count(decimal_sep) != 1:
                raise ValueError("Invalid decimal separator")

            integer, fraction = text.split(decimal_sep)

            if not re.fullmatch(r"[0-9]{1,2}", fraction):
                raise ValueError("Invalid decimal places")
        else:
            integer = text

        # Validate thousands grouping
        if thousands_sep is not None:
            groups = integer.split(thousands_sep)

            if not re.fullmatch(r"[0-9]{1,3}", groups[0]):
                raise ValueError("Invalid thousands grouping")

            if any(
                not re.fullmatch(r"[0-9]{3}", group)
                for group in groups[1:]
            ):
                raise ValueError("Invalid thousands grouping")

            integer = "".join(groups)

        if not re.fullmatch(r"[0-9]+", integer):
            raise ValueError("Invalid amount")

        normalized = sign + integer

        if fraction:
            normalized += "." + fraction

        amount = Decimal(normalized)

    else:
        raise ValueError("Invalid amount type")

    # Validate and return exactly two decimal places
    if not amount.is_finite():
        raise ValueError("Invalid amount")

    if amount.as_tuple().exponent < -2:
        raise ValueError("Too many decimal places")

    try:
        with localcontext() as ctx:
            ctx.prec = max(
                28,
                len(amount.as_tuple().digits),
                amount.adjusted() + 3
            )
            return amount.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc


def parse_datetime(value) -> dt.datetime | None:

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    tashkent_tz = dt.timezone(dt.timedelta(hours=5))

    # Unix timestamp
    if re.fullmatch(r"[0-9]{9,11}", text):
        try:
            return dt.datetime.fromtimestamp(
                int(text),
                tz=tashkent_tz
            ).replace(tzinfo=None)

        except (ValueError, OverflowError, OSError) as exc:
            raise ValueError("Invalid timestamp") from exc

    # ISO datetime
    iso_pattern = (
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
        r"[ T][0-9]{2}:[0-9]{2}"
        r"(?::[0-9]{2})?"
        r"(?:Z|[+-][0-9]{2}:[0-9]{2})?"
    )

    if re.fullmatch(iso_pattern, text):

        try:
            result = dt.datetime.fromisoformat(
                text.replace("Z", "+00:00")
            )

            if result.tzinfo is not None:
                result = result.astimezone(tashkent_tz)

            return result.replace(tzinfo=None)

        except ValueError as exc:
            raise ValueError("Invalid datetime") from exc

    # European and US formats
    formats = (
        "%d.%m.%Y %H:%M:%S",
        "%d.%m.%Y %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
    )

    for fmt in formats:
        try:
            return dt.datetime.strptime(text, fmt)
        except ValueError:
            continue

    raise ValueError(f"Invalid datetime: {value}")


def parse_date(value) -> dt.date | None:

    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    formats = (
        "%Y-%m-%d",
        "%d.%m.%Y",
        "%m/%d/%Y",
    )

    for fmt in formats:
        try:
            return dt.datetime.strptime(
                text, fmt
            ).date()

        except ValueError:
            continue

    raise ValueError(f"Invalid date: {value}")


def parse_weight(value) -> float | None:

    if value is None:
        return None

    text = str(value).strip().lower()

    if not text:
        return None

    match = re.fullmatch(
        r"(-?[0-9]+(?:[.,][0-9]+)?)\s*(kg|g)?",
        text
    )

    if match is None:
        raise ValueError(f"Invalid weight: {value}")

    number = match.group(1)
    unit = match.group(2)

    weight = Decimal(number.replace(",", "."))

    if unit == "g":
        weight = weight / 1000

    return round(float(weight), 3)


def normalize_phone(value) -> str | None:

    if value is None:
        return None

    digits = re.sub(r"\D", "", str(value))

    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits

    if len(digits) == 9:
        return "+998" + digits

    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[1:]

    return None
