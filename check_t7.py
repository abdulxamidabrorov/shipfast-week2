import datetime as dt
import time
import json

from shipfast.api import ApiClient, ApiError

start = time.perf_counter()

client = ApiClient(
    base_url="http://127.0.0.1:8000",
    api_key="dev-key",
)

print("=" * 45)
print("T7 - REST API CLIENT RESULTS")
print("=" * 45)

# Test 1: Exchange rates

day = dt.date(2026, 11, 3)

rates = client.get_rates(day)

print("\n1. Exchange rates:")
print(json.dumps(rates, indent=4))

assert rates["USD"] == 1.0
assert rates["UZS"] > 0
assert rates["KZT"] > 0

print("RATES PASSED")

# Test 2: USD without API request

assert client.get_rate(day, "USD") == 1.0

print("\n2. USD rate: 1.0")
print("USD PASSED")

# Test 3: Cache

cache_start = time.perf_counter()

cached_rates = client.get_rates(day)

assert cached_rates == rates

print("\n3. Cached rates:")
print(
    "Cache time:",
    round(time.perf_counter() - cache_start, 6),
    "seconds"
)

print("CACHE PASSED")

# Test 4: Sunday fallback

sunday = dt.date(2026, 11, 29)
saturday = dt.date(2026, 11, 28)

sunday_rates = client.get_rates(sunday)
saturday_rates = client.get_rates(saturday)

assert sunday_rates == saturday_rates

print("\n4. Sunday fallback:")
print("2026-11-29 -> 2026-11-28")
print("FALLBACK PASSED")

# Test 5: Holiday fallback

holiday = dt.date(2026, 11, 18)
previous_day = dt.date(2026, 11, 17)

assert (
    client.get_rates(holiday)
    == client.get_rates(previous_day)
)

print("\n5. Holiday fallback:")
print("2026-11-18 -> 2026-11-17")
print("HOLIDAY PASSED")

# Test 6: Pagination

customers = client.get_all_customers()

print("\n6. Customers:", len(customers))

assert len(customers) == 2500

print("PAGINATION PASSED")

# Test 7: Invalid API key

bad_client = ApiClient(
    "http://127.0.0.1:8000",
    "wrong-key",
)

try:
    bad_client.get_json(
        "/rates",
        {"date": "2026-11-03"},
    )

except ApiError as exc:
    assert exc.status == 401
    print("\n7. Invalid API key: 401")
    print("AUTH ERROR PASSED")

else:
    raise AssertionError("Expected ApiError")

print(
    "\nExecution time:",
    round(time.perf_counter() - start, 2),
    "seconds"
)

print("\nT7 PASSED")
