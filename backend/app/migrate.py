"""Startup schema sync: create missing tables and add columns that newer versions of the models introduced.

`create_all` only creates tables that don't exist yet, so a column added to a model later would be missing from
an existing database. This adds such columns (never drops anything), with the model's default so
existing rows get a value, and widens numeric columns a newer version made wider.
"""

import gzip
import json
import logging

from sqlalchemy import Engine, inspect, text

from .database import Base

log = logging.getLogger(__name__)


def _literal(value, dialect: str = "") -> str:
    if isinstance(value, bool):
        # Postgres booleans are a real type and refuse DEFAULT 0 / 1; Oracle and SQLite store them as numbers
        if dialect == "postgresql":
            return "true" if value else "false"
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def _upgrade_split_tables(engine: Engine) -> None:
    """Split bills first stored participants as user ids; now they are split_members rows (users or guests).

    The bill, share and settlement tables are recreated (only while they are still empty), and split_members
    gets a nullable user_id without the (group, user) unique key, since guests have no user.
    """
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "split_shares" not in tables or "user_id" not in {c["name"].lower() for c in inspector.get_columns("split_shares")}:
        return
    old = ("split_shares", "split_settlements", "split_bills")
    with engine.begin() as conn:
        rows = sum(conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in old)
        if rows:
            raise RuntimeError(
                "Split bill tables hold data in the old layout (participants by user id). "
                "Move it by hand before upgrading: see docs/DATABASE.md"
            )
        for t in old:
            conn.execute(text(f"DROP TABLE {t}"))
        if engine.dialect.name == "oracle":
            conn.execute(text("ALTER TABLE split_members DROP CONSTRAINT uq_split_member"))
            conn.execute(text("ALTER TABLE split_members MODIFY (user_id NULL)"))
        elif engine.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE split_members DROP CONSTRAINT IF EXISTS uq_split_member"))
            conn.execute(text("ALTER TABLE split_members ALTER COLUMN user_id DROP NOT NULL"))
    log.warning("Schema update: split bill tables moved to member-based participants")


# (table, column, precision, scale): numeric columns a newer version made wider. Widening keeps every value.
_WIDER = (
    ("holdings", "units", 20, 8),  # was (18, 6): crypto is counted to 8 decimals (one satoshi)
)


def _widen_columns(engine: Engine) -> None:
    """Give older databases the wider numeric columns. SQLite does not enforce a column's scale, so it is skipped."""
    dialect = engine.dialect.name
    if dialect not in ("postgresql", "oracle"):
        return
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, precision, scale in _WIDER:
            col = next((c for c in inspector.get_columns(table) if c["name"].lower() == column), None)
            if col is None or (getattr(col["type"], "scale", None) or 0) >= scale:
                continue
            if dialect == "oracle":
                conn.execute(text(f"ALTER TABLE {table} MODIFY ({column} NUMBER({precision},{scale}))"))
            else:
                conn.execute(text(f"ALTER TABLE {table} ALTER COLUMN {column} TYPE NUMERIC({precision},{scale})"))
            log.warning("Schema update: widened %s.%s to (%s,%s)", table, column, precision, scale)


def _data_fixups(engine: Engine) -> None:
    """Idempotent corrections for rules newer versions enforce on existing rows."""
    with engine.begin() as conn:
        # Nobody can be an admin's manager
        conn.execute(text("UPDATE app_users SET manager_id = NULL WHERE role = 'ADMIN' AND manager_id IS NOT NULL"))
        # Users are no longer told when access is taken away; hide such notices sent by older versions
        conn.execute(text("DELETE FROM notifications WHERE message LIKE '% removed from your plan by %'"))
        # Categories from before 'is_added': a shown one was added by the user, a hidden one was only hidden
        conn.execute(text("UPDATE user_categories SET is_added = :yes WHERE is_added IS NULL AND is_hidden = :no").bindparams(yes=True, no=False))
        conn.execute(text("UPDATE user_categories SET is_added = :no WHERE is_added IS NULL").bindparams(no=False))
        # Money received from before income categories: one typed in or imported had its category as its source
        # (Salary, Dividend…); one recorded from an SMS / UPI alert has the payer there, so it is just money received
        conn.execute(text("UPDATE funds SET category = SUBSTR(source, 1, 50) WHERE category IS NULL AND origin IS NULL"))
        conn.execute(text("UPDATE funds SET category = 'Money received' WHERE category IS NULL"))
        # Account backups from before 'email' was stored: read it from the backup so the owner can restore / erase it
        rows = conn.execute(text("SELECT id, payload FROM data_backups WHERE kind = 'USER' AND email IS NULL")).all()
        for backup_id, payload in rows:
            try:
                email = json.loads(gzip.decompress(payload))["tables"]["app_users"][0]["email"]
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                continue
            conn.execute(text("UPDATE data_backups SET email = :email WHERE id = :id").bindparams(email=email, id=backup_id))


def sync_schema(engine: Engine) -> None:
    _upgrade_split_tables(engine)
    Base.metadata.create_all(engine)
    inspector = inspect(engine)
    oracle = engine.dialect.name == "oracle"
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            existing = {c["name"].lower() for c in inspector.get_columns(table.name)}
            for col in table.columns:
                if col.name.lower() in existing:
                    continue
                ddl = f"{col.name} {col.type.compile(dialect=engine.dialect)}"
                default = col.default.arg if col.default is not None and col.default.is_scalar else None
                if default is not None:
                    ddl += f" DEFAULT {_literal(default, engine.dialect.name)}"
                if not col.nullable and default is not None:
                    ddl += " NOT NULL"
                sql = f"ALTER TABLE {table.name} ADD ({ddl})" if oracle else f"ALTER TABLE {table.name} ADD COLUMN {ddl}"
                conn.execute(text(sql))
                log.warning("Schema update: added column %s.%s", table.name, col.name)
    _widen_columns(engine)
    _data_fixups(engine)
