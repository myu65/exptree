"""Storage backends for ExpTree records (SQLite / DuckDB / Postgres / Snowflake / Databricks).

The file-based format (YAML trees, JSONL ledgers) stays the source of truth for
git-friendly work. A SQL store is a *projection* for querying, dashboards and
sharing across a team.

Usage (CLI):
    exptree store init   --backend sqlite --dsn data/exptree.sqlite
    exptree store sync   --backend sqlite --dsn data/exptree.sqlite ledger.jsonl
    exptree store list   --backend sqlite --dsn data/exptree.sqlite
    exptree store query  --backend sqlite --dsn data/exptree.sqlite "SELECT ..."

Backends
--------
sqlite      stdlib sqlite3 (zero dependency)
duckdb      python duckdb if installed, otherwise the duckdb CLI (DUCKDB_EXE)
postgres    psycopg (v3) or psycopg2; DSN like postgresql://user:pass@host/db
snowflake   snowflake-connector-python; DSN like snowflake://user:pass@account/db/schema
databricks  databricks-sql-connector; DSN like databricks://token:...@host:443/warehouse
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
import urllib.parse
from pathlib import Path
from typing import Any, Iterable

__all__ = ["open_store", "Store", "DDL", "TABLES"]

TABLES = ("experiments", "literature", "reports")

# portable column types per dialect
_TYPES = {
    "sqlite": {"text": "TEXT", "int": "INTEGER", "float": "REAL"},
    "duckdb": {"text": "VARCHAR", "int": "BIGINT", "float": "DOUBLE"},
    "postgres": {"text": "TEXT", "int": "BIGINT", "float": "DOUBLE PRECISION"},
    "snowflake": {"text": "VARCHAR", "int": "NUMBER", "float": "FLOAT"},
    "databricks": {"text": "STRING", "int": "BIGINT", "float": "DOUBLE"},
}

_COLUMNS = {
    "experiments": [
        ("id", "text"), ("project", "text"), ("ts", "text"), ("hypothesis_ids", "text"),
        ("process", "text"), ("measurements", "text"), ("cost", "text"),
        ("provenance", "text"), ("links", "text"), ("outcome", "text"), ("note", "text"),
    ],
    "literature": [
        ("paper_id", "text"), ("title", "text"), ("authors", "text"), ("year", "int"),
        ("venue", "text"), ("doi", "text"), ("arxiv_id", "text"), ("url", "text"),
        ("citations", "int"), ("abstract", "text"), ("summary_ja", "text"),
        ("summary_status", "text"), ("tags", "text"), ("categories", "text"),
        ("pdf_path", "text"), ("note_path", "text"),
    ],
    "reports": [
        ("id", "text"), ("project", "text"), ("ts", "text"), ("title", "text"),
        ("tree_path", "text"), ("html", "text"), ("meta", "text"),
    ],
}

_PK = {"experiments": "id", "literature": "paper_id", "reports": "id"}


def ddl(backend: str) -> list[str]:
    """CREATE TABLE statements for the backend's dialect."""
    t = _TYPES[backend]
    out = []
    for table, cols in _COLUMNS.items():
        col_sql = ", ".join(f"{name} {t[kind]}" for name, kind in cols)
        pk = _PK[table]
        out.append(f"CREATE TABLE IF NOT EXISTS {table} ({col_sql}, PRIMARY KEY ({pk}))")
    return out


DDL = {b: ddl(b) for b in _TYPES}


class Store:
    """Thin common interface: init / upsert / list / query."""

    backend = "base"

    def init(self) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def execute(self, sql: str, params: Iterable[Any] | None = None) -> None:  # pragma: no cover
        raise NotImplementedError

    def query(self, sql: str, params: Iterable[Any] | None = None) -> list[dict[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    # ---- convenience

    def upsert_experiment(self, rec: dict[str, Any]) -> None:
        row = {
            "id": rec.get("id"), "project": rec.get("project"), "ts": rec.get("ts"),
            "hypothesis_ids": json.dumps(rec.get("hypothesis_ids") or [], ensure_ascii=False),
            "process": json.dumps(rec.get("process") or {}, ensure_ascii=False),
            "measurements": json.dumps(rec.get("measurements") or [], ensure_ascii=False),
            "cost": json.dumps(rec.get("cost") or {}, ensure_ascii=False),
            "provenance": json.dumps(rec.get("provenance") or {}, ensure_ascii=False),
            "links": json.dumps(rec.get("links") or {}, ensure_ascii=False),
            "outcome": json.dumps(rec.get("outcome") or {}, ensure_ascii=False),
            "note": rec.get("note") or "",
        }
        cols = ", ".join(row.keys())
        ph = ", ".join(["?"] * len(row))
        self.execute(f"INSERT OR REPLACE INTO experiments ({cols}) VALUES ({ph})", list(row.values()))

    def upsert_literature(self, item: dict[str, Any]) -> None:
        row = {name: item.get(name) for name, _ in _COLUMNS["literature"]}
        for k in ("authors", "tags", "categories"):
            if isinstance(row.get(k), (list, tuple)):
                row[k] = ", ".join(str(x) for x in row[k])
        cols = ", ".join(row.keys())
        ph = ", ".join(["?"] * len(row))
        self.execute(f"INSERT OR REPLACE INTO literature ({cols}) VALUES ({ph})", list(row.values()))

    def save_report(self, *, project: str, title: str, tree_path: str, html: str,
                    meta: dict[str, Any] | None = None) -> str:
        """Store a rendered report (HTML text) in the `reports` table; returns its id."""
        rows = self.query("SELECT id FROM reports ORDER BY id")
        n = 0
        for r in rows:
            rid = str(r.get("id", ""))
            if rid.startswith("R-") and rid[2:].isdigit():
                n = max(n, int(rid[2:]))
        rid = f"R-{n + 1:03d}"
        rec = {"id": rid, "project": project, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "title": title, "tree_path": tree_path, "html": html,
               "meta": json.dumps(meta or {}, ensure_ascii=False)}
        cols = ", ".join(rec.keys())
        ph = ", ".join(["?"] * len(rec))
        self.execute(f"INSERT OR REPLACE INTO reports ({cols}) VALUES ({ph})", list(rec.values()))
        return rid

    def list_reports(self, project: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT id, project, ts, title, tree_path, meta FROM reports"
        if project:
            return self.query(sql + " WHERE project = ? ORDER BY id", [project])
        return self.query(sql + " ORDER BY id")

    def get_report(self, rid: str) -> dict[str, Any] | None:
        rows = self.query("SELECT * FROM reports WHERE id = ?", [rid])
        return rows[0] if rows else None

    def list_experiments(self, project: str | None = None) -> list[dict[str, Any]]:
        if project:
            return self.query("SELECT * FROM experiments WHERE project = ? ORDER BY ts", [project])
        return self.query("SELECT * FROM experiments ORDER BY ts")

    def close(self) -> None:
        pass


class SQLiteStore(Store):
    backend = "sqlite"

    def __init__(self, dsn: str):
        self.path = dsn
        Path(dsn).parent.mkdir(parents=True, exist_ok=True) if os.path.dirname(dsn) else None
        self.conn = sqlite3.connect(dsn)
        self.conn.row_factory = sqlite3.Row

    def init(self) -> None:
        for stmt in DDL["sqlite"]:
            self.conn.execute(stmt)
        self.conn.commit()

    def execute(self, sql: str, params: Iterable[Any] | None = None) -> None:
        self.conn.execute(sql, list(params or []))
        self.conn.commit()

    def query(self, sql: str, params: Iterable[Any] | None = None) -> list[dict[str, Any]]:
        cur = self.conn.execute(sql, list(params or []))
        return [dict(r) for r in cur.fetchall()]

    def close(self) -> None:
        self.conn.close()


class DuckDBStore(Store):
    backend = "duckdb"

    def __init__(self, dsn: str):
        self.path = dsn
        self.conn = None
        try:
            import duckdb  # type: ignore
            self.conn = duckdb.connect(dsn)
        except Exception:  # noqa: BLE001 - fall back to the CLI
            self.conn = None
        self.cli = self._find_cli()

    @staticmethod
    def _find_cli() -> str | None:
        for p in (os.environ.get("DUCKDB_EXE"), "duckdb"):
            if p and (Path(p).exists() or p == "duckdb"):
                return p
        return None

    def _cli(self, sql: str, json_out: bool = False) -> str:
        cmd = [self.cli, "-no-agent"] + (["-json"] if json_out else []) + [self.path, sql]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=120)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip())
        return proc.stdout

    def init(self) -> None:
        for stmt in DDL["duckdb"]:
            if self.conn is not None:
                self.conn.execute(stmt)
            else:
                self._cli(stmt)

    @staticmethod
    def _inline(sql: str, params: list[Any]) -> str:
        """Inline ? placeholders for the CLI (no server-side binding)."""
        out = []
        it = iter(params)
        for ch in sql:
            if ch == "?":
                v = next(it)
                if v is None:
                    out.append("NULL")
                elif isinstance(v, (int, float)):
                    out.append(str(v))
                else:
                    out.append("'" + str(v).replace("'", "''") + "'")
            else:
                out.append(ch)
        return "".join(out)

    def execute(self, sql: str, params: Iterable[Any] | None = None) -> None:
        params = list(params or [])
        if self.conn is not None:
            self.conn.execute(sql, params) if params else self.conn.execute(sql)
        else:
            self._cli(self._inline(sql, params) if params else sql)

    def query(self, sql: str, params: Iterable[Any] | None = None) -> list[dict[str, Any]]:
        params = list(params or [])
        if params and self.conn is None:
            sql = self._inline(sql, params)
        if self.conn is not None:
            cur = self.conn.execute(sql)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        out = self._cli(sql, json_out=True).strip()
        return json.loads(out) if out else []


class DBAPIStore(Store):
    """Postgres / Snowflake / Databricks via their DB-API drivers (optional)."""

    backend = "dbapi"
    driver_hint = ""

    def __init__(self, dsn: str):
        self.dsn = dsn
        self.conn = self._connect()

    def _connect(self):  # pragma: no cover - optional drivers
        raise NotImplementedError

    def init(self) -> None:
        cur = self.conn.cursor()
        for stmt in DDL[self.backend]:
            cur.execute(stmt)
        self.conn.commit()

    def execute(self, sql: str, params: Iterable[Any] | None = None) -> None:
        cur = self.conn.cursor()
        cur.execute(sql, list(params or []))
        self.conn.commit()

    def query(self, sql: str, params: Iterable[Any] | None = None) -> list[dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute(sql, list(params or []))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


class PostgresStore(DBAPIStore):
    backend = "postgres"
    driver_hint = "pip install psycopg[binary]  (or psycopg2)"

    def _connect(self):
        try:
            import psycopg  # type: ignore
            return psycopg.connect(self.dsn)
        except ImportError:
            try:
                import psycopg2  # type: ignore
                return psycopg2.connect(self.dsn)
            except ImportError as e:
                raise RuntimeError(f"postgres driver missing: {self.driver_hint}") from e


class SnowflakeStore(DBAPIStore):
    backend = "snowflake"
    driver_hint = "pip install snowflake-connector-python"

    def _connect(self):
        try:
            import snowflake.connector  # type: ignore
        except ImportError as e:
            raise RuntimeError(f"snowflake driver missing: {self.driver_hint}") from e
        u = urllib.parse.urlparse(self.dsn)
        return snowflake.connector.connect(
            user=urllib.parse.unquote(u.username or ""),
            password=urllib.parse.unquote(u.password or ""),
            account=u.hostname or "",
            database=(u.path or "/").strip("/") or None,
            schema=u.query or None,
        )


class DatabricksStore(DBAPIStore):
    backend = "databricks"
    driver_hint = "pip install databricks-sql-connector"

    def _connect(self):
        try:
            from databricks import sql as dbsql  # type: ignore
        except ImportError as e:
            raise RuntimeError(f"databricks driver missing: {self.driver_hint}") from e
        u = urllib.parse.urlparse(self.dsn)
        return dbsql.connect(
            server_hostname=u.hostname or "",
            http_path=urllib.parse.unquote(u.path or ""),
            access_token=urllib.parse.unquote(u.password or ""),
        )


_BACKENDS = {
    "sqlite": SQLiteStore,
    "duckdb": DuckDBStore,
    "postgres": PostgresStore,
    "snowflake": SnowflakeStore,
    "databricks": DatabricksStore,
}


def open_store(backend: str, dsn: str) -> Store:
    if backend not in _BACKENDS:
        raise SystemExit(f"unknown backend: {backend} (choose from {', '.join(_BACKENDS)})")
    return _BACKENDS[backend](dsn)
