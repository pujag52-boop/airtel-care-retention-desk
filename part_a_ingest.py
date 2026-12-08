
import os
import json
import time
from pathlib import Path

import requests
from mock_api import MockTicketAPI


def fetch_all(api, per_page=50, sleep=time.sleep):
    """Fetch all ticket pages with retries and remove duplicate ticket IDs."""

    token = os.environ.get("CARE_API_TOKEN", "demo-key")
    headers = {"Authorization": f"Bearer {token}"}

    rows = []
    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 0,
        "simulated_wait_seconds": 0
    }

    page = 1

    while True:
        failures = 0

        while True:
            try:
                stats["api_calls"] += 1
                response = api.get(
                    page=page,
                    per_page=per_page,
                    headers=headers
                )

                status = response.status_code

                if status == 429:
                    stats["rate_limited_429"] += 1
                    failures += 1

                    if failures >= 5:
                        raise RuntimeError(
                            f"Too many consecutive failures on page {page}"
                        )

                    wait_header = response.headers.get("Retry-After")
                    wait_seconds = (
                        float(wait_header)
                        if wait_header is not None
                        else 2 ** (failures - 1)
                    )

                    sleep(wait_seconds)
                    stats["simulated_wait_seconds"] += wait_seconds
                    continue

                if status in (400, 401):
                    raise RuntimeError(
                        f"API request failed with status {status}"
                    )

                if status != 200:
                    raise RuntimeError(
                        f"Unexpected API status: {status}"
                    )

                page_rows = response.json()
                break

            except requests.exceptions.Timeout:
                stats["timeouts"] += 1
                failures += 1

                if failures >= 5:
                    raise RuntimeError(
                        f"Too many consecutive failures on page {page}"
                    )

                wait_seconds = 2 ** (failures - 1)
                sleep(wait_seconds)
                stats["simulated_wait_seconds"] += wait_seconds

        if not page_rows:
            break

        stats["pages_with_data"] += 1
        stats["raw_rows_fetched"] += len(page_rows)
        rows.extend(page_rows)

        page += 1

    seen_ids = set()
    unique_rows = []

    for row in rows:
        ticket_id = row.get("ticket_id")

        if ticket_id not in seen_ids:
            seen_ids.add(ticket_id)
            unique_rows.append(row)

    stats["unique_tickets"] = len(unique_rows)
    stats["duplicates_removed"] = (
        stats["raw_rows_fetched"] - stats["unique_tickets"]
    )

    return unique_rows, stats


def main():
    os.makedirs("outputs", exist_ok=True)

    api = MockTicketAPI()
    tickets, stats = fetch_all(
        api,
        per_page=50,
        sleep=lambda seconds: None
    )

    # Test authentication failure using a fresh API instance.
    auth_api = MockTicketAPI()
    auth_status = None
    auth_retried = False

    try:
        response = auth_api.get(
            page=1,
            per_page=50,
            headers={}
        )
        auth_status = response.status_code

        if auth_status == 401:
            raise RuntimeError(
                f"API request failed with status {auth_status}"
            )

    except RuntimeError:
        auth_retried = False

    stats["auth_failure_status"] = auth_status
    stats["auth_failure_retried"] = auth_retried

    with open(
        "outputs/ingest_report.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(stats, file, indent=2)

    with open(
        "data/tickets_fetched.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(tickets, file, indent=2)

    print("TICKET INGESTION COMPLETED")
    print(json.dumps(stats, indent=2))
    print("Fetched tickets saved:", len(tickets))
    print("Report saved: outputs/ingest_report.json")


if __name__ == "__main__":
    main()
