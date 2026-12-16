"""Generate an intentionally messy SaaS DuckDB dataset for demo and tests."""

from __future__ import annotations

from pathlib import Path

import duckdb


def default_db_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "saas_messy.duckdb"


def seed_database(
    db_path: Path | None = None,
    *,
    in_memory: bool = False,
) -> duckdb.DuckDBPyConnection:
    """Create tables and seed conflicting / ambiguous metric columns."""
    path = db_path or default_db_path()
    if in_memory:
        conn = duckdb.connect(":memory:")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
        conn = duckdb.connect(str(path))

    conn.execute(
        """
        CREATE TABLE accounts (
            account_id VARCHAR PRIMARY KEY,
            account_name VARCHAR,
            segment VARCHAR,
            region VARCHAR,
            is_test_account BOOLEAN,
            created_at TIMESTAMP
        );

        CREATE TABLE subscriptions (
            subscription_id VARCHAR PRIMARY KEY,
            account_id VARCHAR,
            status VARCHAR,
            gross_arr DOUBLE,
            net_recognized_arr DOUBLE,
            raw_bookings DOUBLE,
            arr_as_of_date DATE,
            trial_churn_flag BOOLEAN,
            paid_churn_flag BOOLEAN
        );
        """
    )

    accounts = [
        ("A001", "Acme Corp", "enterprise", "us-east", False, "2022-01-15 10:00:00"),
        ("A002", "Globex LLC", "mid_market", "eu-west", False, "2022-06-01 09:30:00"),
        ("A003", "Initech", "smb", "us-west", False, "2023-02-20 14:00:00"),
        ("A004", "Umbrella Co", "enterprise", "apac", False, "2021-11-05 08:00:00"),
        ("A005", "Stark Industries", "enterprise", "us-east", False, "2020-07-12 12:00:00"),
        ("T900", "QA Sandbox", "smb", "us-east", True, "2024-01-01 00:00:00"),
        ("T901", "Demo Tenant", "smb", "eu-west", True, "2024-02-01 00:00:00"),
    ]

    conn.executemany(
        "INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?)",
        accounts,
    )

    # gross_arr > net_recognized_arr; raw_bookings includes one-time; test accounts inflated.
    subscriptions = [
        ("S001", "A001", "active", 120_000.0, 108_000.0, 150_000.0, "2024-12-01", False, False),
        ("S002", "A002", "active", 45_000.0, 42_000.0, 55_000.0, "2024-12-01", False, False),
        ("S003", "A003", "past_due", 12_000.0, 10_500.0, 20_000.0, "2024-12-01", False, False),
        ("S004", "A004", "active", 250_000.0, 230_000.0, 280_000.0, "2024-12-01", False, False),
        ("S005", "A005", "cancelled", 80_000.0, 0.0, 95_000.0, "2024-12-01", True, True),
        ("S006", "A003", "active", 8_000.0, 7_500.0, 12_000.0, "2024-12-01", False, False),
        ("S900", "T900", "active", 999_999.0, 888_888.0, 1_000_000.0, "2024-12-01", False, False),
        ("S901", "T901", "active", 500_000.0, 450_000.0, 600_000.0, "2024-12-01", False, False),
    ]

    conn.executemany(
        "INSERT INTO subscriptions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        subscriptions,
    )

    return conn


def main() -> None:
    path = default_db_path()
    seed_database(path)
    print(f"Seeded messy SaaS database at {path}")


if __name__ == "__main__":
    main()