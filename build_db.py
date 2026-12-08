from pathlib import Path
import csv
import sqlite3

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "care.db"
SCHEMA_PATH = ROOT / "schema.sql"
OUTPUT_DIR = ROOT / "outputs"

def open_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def read_csv(filename):
    path = ROOT / filename
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def value(row, column):
    result = row.get(column, "")
    if result is None or str(result).strip() == "":
        return None
    return result

def as_int(row, column):
    v = value(row, column)
    return None if v is None else int(float(v))

def as_float(row, column):
    v = value(row, column)
    return None if v is None else float(v)

def as_bool_int(row, column):
    v = value(row, column)
    if v is None:
        return None
    return 1 if str(v).strip().lower() in ("true", "1", "yes") else 0

def load_data(conn):
    cur = conn.cursor()

    # PLANS
    rows = read_csv("data/plans.csv")
    cur.executemany(
        """INSERT INTO plans
        (plan_id, plan_name, line, monthly_price_inr, data_cap_gb)
        VALUES (?, ?, ?, ?, ?)""",
        [
            (
                value(r, "plan_id"),
                value(r, "plan_name"),
                value(r, "line"),
                as_int(r, "monthly_price_inr"),
                as_int(r, "data_cap_gb")
            )
            for r in rows
        ]
    )

    # AGENTS
    rows = read_csv("data/agents.csv")
    cur.executemany(
        """INSERT INTO agents
        (agent_id, agent_name, city, hours_before, hours_after)
        VALUES (?, ?, ?, ?, ?)""",
        [
            (
                value(r, "agent_id"),
                value(r, "agent_name"),
                value(r, "city"),
                as_float(r, "hours_before"),
                as_float(r, "hours_after")
            )
            for r in rows
        ]
    )

    # SUBSCRIBERS
    # Bookkeeping columns are intentionally excluded.
    # country is omitted so SQLite applies DEFAULT 'India'.
    rows = read_csv("data/clean/subscribers.csv")
    cur.executemany(
        """INSERT INTO subscribers
        (subscriber_id, name, phone, city, plan_id, contract,
         tenure_months, monthly_charges_inr, support_calls_30d,
         autopay, signup_date, cancellation_reason,
         retention_offer_declined, churned)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                value(r, "subscriber_id"),
                value(r, "name"),
                value(r, "phone"),
                value(r, "city"),
                value(r, "plan_id"),
                value(r, "contract"),
                as_int(r, "tenure_months"),
                as_float(r, "monthly_charges_inr"),
                as_int(r, "support_calls_30d"),
                1 if value(r, "autopay") == "Yes" else 0,
                value(r, "signup_date"),
                value(r, "cancellation_reason"),
                as_bool_int(r, "retention_offer_declined"),
                as_bool_int(r, "churned")
            )
            for r in rows
        ]
    )

    # TICKETS
    rows = read_csv("data/clean/tickets.csv")
    cur.executemany(
        """INSERT INTO tickets
        (ticket_id, subscriber_id, created_at, category, channel,
         priority, city, agent_id, resolution_hours, text)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                value(r, "ticket_id"),
                value(r, "subscriber_id"),
                value(r, "created_at"),
                value(r, "category"),
                value(r, "channel"),
                value(r, "priority"),
                value(r, "city"),
                value(r, "agent_id"),
                as_float(r, "resolution_hours"),
                value(r, "text")
            )
            for r in rows
        ]
    )

    # MONTHLY USAGE
    rows = read_csv("data/clean/monthly_usage.csv")
    cur.executemany(
        """INSERT INTO monthly_usage
        (subscriber_id, month, data_gb)
        VALUES (?, ?, ?)""",
        [
            (
                value(r, "subscriber_id"),
                value(r, "month"),
                as_float(r, "data_gb")
            )
            for r in rows
        ]
    )


def run_constraint_tests(conn):
    import csv

    results = []

    # Use a real subscriber as the valid base record.
    columns = [
        "subscriber_id", "name", "phone", "city", "plan_id",
        "contract", "tenure_months", "monthly_charges_inr",
        "autopay", "signup_date", "cancellation_reason",
        "retention_offer_declined", "churned"
    ]

    base_values = conn.execute(
        """SELECT subscriber_id, name, phone, city, plan_id,
        contract, tenure_months, monthly_charges_inr, autopay,
        signup_date, cancellation_reason,
        retention_offer_declined, churned
        FROM subscribers WHERE subscriber_id = 'S0001'"""
    ).fetchone()

    base = dict(zip(columns, base_values))

    def insert_subscriber(record, include_support=True):
        fields = columns.copy()
        values = [record[c] for c in columns]

        if include_support:
            fields.append("support_calls_30d")
            values.append(0)

        placeholders = ", ".join(["?"] * len(fields))
        sql = (
            f"INSERT INTO subscribers ({', '.join(fields)}) "
            f"VALUES ({placeholders})"
        )
        conn.execute(sql, values)

    def failed_insert(test_name, action):
        conn.execute("SAVEPOINT constraint_test")
        raised = False
        message = ""

        try:
            action()
        except sqlite3.IntegrityError as exc:
            raised = True
            message = str(exc)
        except Exception:
            conn.execute("ROLLBACK TO constraint_test")
            conn.execute("RELEASE constraint_test")
            raise
        else:
            message = "No IntegrityError raised"

        conn.execute("ROLLBACK TO constraint_test")
        conn.execute("RELEASE constraint_test")

        results.append((test_name, raised, message))

    # 1. Unknown plan foreign key
    def test_unknown_plan():
        record = base.copy()
        record["subscriber_id"] = "SBTEST01"
        record["phone"] = "9000000001"
        record["plan_id"] = "P99"
        insert_subscriber(record)

    failed_insert("fk_unknown_plan", test_unknown_plan)

    # 2. Duplicate primary key
    def test_duplicate_pk():
        record = base.copy()
        record["phone"] = "9000000002"
        insert_subscriber(record)

    failed_insert("pk_duplicate", test_duplicate_pk)

    # 3. Duplicate unique phone
    def test_unique_phone():
        record = base.copy()
        record["subscriber_id"] = "SBTEST03"
        insert_subscriber(record)

    failed_insert("unique_phone", test_unique_phone)

    # 4. NULL subscriber name
    def test_not_null_name():
        record = base.copy()
        record["subscriber_id"] = "SBTEST04"
        record["phone"] = "9000000004"
        record["name"] = None
        insert_subscriber(record)

    failed_insert("not_null_name", test_not_null_name)

    # 5. Ticket with unknown subscriber
    def test_unknown_subscriber():
        ticket = conn.execute(
            """SELECT ticket_id, subscriber_id, created_at,
            category, channel, priority, city, agent_id,
            resolution_hours, text
            FROM tickets LIMIT 1"""
        ).fetchone()

        ticket = list(ticket)
        ticket[0] = "TBTEST05"
        ticket[1] = "S9999"

        conn.execute(
            """INSERT INTO tickets
            (ticket_id, subscriber_id, created_at, category,
             channel, priority, city, agent_id,
             resolution_hours, text)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ticket
        )

    failed_insert("fk_unknown_subscriber", test_unknown_subscriber)

    # 6. Defaults test: omit country and support_calls_30d.
    conn.execute("SAVEPOINT defaults_test")

    record = base.copy()
    record["subscriber_id"] = "SBTEST06"
    record["phone"] = "9000000006"

    try:
        insert_subscriber(record, include_support=False)

        country, support_calls = conn.execute(
            """SELECT country, support_calls_30d
            FROM subscribers WHERE subscriber_id = 'SBTEST06'"""
        ).fetchone()

        message = (
            f"country={country};support_calls_30d={support_calls}"
        )
        raised = False

    except sqlite3.IntegrityError as exc:
        message = str(exc)
        raised = True

    finally:
        conn.execute("ROLLBACK TO defaults_test")
        conn.execute("RELEASE defaults_test")

    results.append(("defaults", raised, message))

    output_path = OUTPUT_DIR / "constraint_tests.csv"

    with output_path.open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.writer(f)
        writer.writerow(["test", "raised", "message"])
        writer.writerows(results)

    print("\\nCONSTRAINT TESTS:")
    for test, raised, message in results:
        print(test, "|", raised, "|", message)


def main():
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError("schema.sql is missing")

    OUTPUT_DIR.mkdir(exist_ok=True)

    with open_db() as conn:
        conn.executescript(
            SCHEMA_PATH.read_text(encoding="utf-8")
        )
        load_data(conn)
        run_constraint_tests(conn)

        table_names = [
            "plans",
            "subscribers",
            "agents",
            "tickets",
            "monthly_usage"
        ]

        counts = []
        for table in table_names:
            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            counts.append((table, count))

        with (OUTPUT_DIR / "db_counts.csv").open(
            "w", encoding="utf-8", newline=""
        ) as f:
            writer = csv.writer(f)
            writer.writerow(["table", "rows"])
            writer.writerows(counts)

        print("DATABASE LOAD COMPLETED")
        for table, count in counts:
            print(f"{table}: {count}")

        fk_status = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]
        print("FOREIGN KEYS ENABLED:", fk_status == 1)

if __name__ == "__main__":
    main()
