"""Replace the rows in kpi_monthly with the generated ones, as kpi_admin.

One transaction, so a failure leaves the old rows. Run with: uv run python -m db.seed
"""

import pymysql

from db.generate import KpiRow, generate_rows
from db.settings import connect, load_settings, require_passwords

INSERT = (
    "INSERT INTO kpi_monthly (month, region, revenue, orders, new_customers, "
    "active_customers, churned_customers, marketing_spend, refunds) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
)


def seed(connection, rows: list[KpiRow]) -> None:
    try:
        with connection.cursor() as cursor:
            # DELETE, not TRUNCATE: TRUNCATE commits at once and needs the DROP privilege.
            cursor.execute("DELETE FROM kpi_monthly")
            cursor.executemany(INSERT, rows)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def main() -> None:
    settings = load_settings()
    require_passwords(settings, "db_admin_password")
    rows = generate_rows()
    try:
        with connect(
            settings, settings.db_admin_user, settings.db_admin_password, settings.db_name
        ) as connection:
            seed(connection, rows)
    except pymysql.Error as error:
        raise SystemExit(f"Seeding failed: MySQL error {error.args[0]}.") from None
    print(f"Seeded {len(rows)} rows into {settings.db_name}.kpi_monthly.")


if __name__ == "__main__":
    main()
