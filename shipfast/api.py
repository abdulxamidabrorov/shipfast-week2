"""T7: client for the ShipFast partner API."""
from __future__ import annotations

import datetime as dt
import time

import requests


class ApiError(Exception):

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:

    def __init__(
        self,
        base_url,
        api_key,
        timeout=2.0,
        max_retries=4,
        backoff=0.5,
        sleep=time.sleep,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep

        self._rates_cache = {}

    def get_json(self, path, params=None):

        url = self.base_url + "/" + path.lstrip("/")

        headers = {
            "X-API-Key": self.api_key
        }

        retry_statuses = {
            429, 500, 502, 503, 504
        }

        for attempt in range(self.max_retries + 1):

            delay = self.backoff * (2 ** attempt)

            try:
                response = requests.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=self.timeout,
                )

            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
            ) as exc:

                if attempt == self.max_retries:
                    raise ApiError(None, str(exc)) from exc

                self.sleep(delay)
                continue

            status = response.status_code

            # Successful request

            if status == 200:
                return response.json()

            # Non-retryable HTTP error

            if status not in retry_statuses:
                raise ApiError(status)

            # Retry limit reached

            if attempt == self.max_retries:
                raise ApiError(status)

            # Retry-After overrides backoff

            retry_after = response.headers.get(
                "Retry-After"
            )

            if retry_after is not None:
                try:
                    delay = float(retry_after)

                    if delay < 0:
                        delay = self.backoff * (2 ** attempt)

                except ValueError:
                    pass

            self.sleep(delay)

    def get_rates(self, day: dt.date) -> dict:

        # Return cached result

        if day in self._rates_cache:
            return self._rates_cache[day]

        # Search requested day and 7 previous days

        for offset in range(8):

            current_day = day - dt.timedelta(days=offset)

            try:
                response = self.get_json(
                    "/rates",
                    params={
                        "date": current_day.isoformat()
                    },
                )

            except ApiError as exc:

                if exc.status == 404:
                    continue

                raise

            rates = response["rates"]

            # Cache result for the requested day

            self._rates_cache[day] = rates

            return rates

        raise ApiError(
            404,
            f"No rates available for {day}",
        )

    def get_rate(
        self,
        day: dt.date,
        currency: str,
    ) -> float:

        currency = currency.strip().upper()

        if currency == "USD":
            return 1.0

        rates = self.get_rates(day)

        return float(rates[currency])

    def get_all_customers(self) -> list:

        customers = []
        page = 1

        while page is not None:

            response = self.get_json(
                "/customers",
                params={"page": page},
            )

            customers.extend(response["items"])

            page = response["next_page"]

        return customers