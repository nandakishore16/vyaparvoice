"""Initialize fresh Cloud SQL demo databases through an approved operator connection."""
from argparse import ArgumentParser
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url


def write_private(path: Path, value: str):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
        stream.write(value + "\n")


def connect(url, **kwargs):
    return psycopg.connect(url.set(drivername="postgresql").render_as_string(hide_password=False), **kwargs)


def provision(admin, name, password, read_only):
    identity = sql.Identifier(name)
    with closing(connect(admin.set(database="postgres"), autocommit=True)) as connection:
        connection.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(identity, sql.Literal(password)))
        connection.execute(sql.SQL("CREATE DATABASE {}").format(identity))
        connection.execute(sql.SQL("REVOKE CONNECT, TEMPORARY ON DATABASE {} FROM PUBLIC").format(identity))
        connection.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(identity, identity))

    database = admin.set(database=name)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, timeout=90,
                   env={**os.environ, "DATABASE_URL": database.render_as_string(hide_password=False)})
    with connect(database) as connection:
        connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        connection.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(identity))
        if read_only:
            for grants in (
                "SELECT (id,name,unit,stock,price_paise) ON products",
                "SELECT (id,entry_type,amount_paise) ON ledger_entries",
                "SELECT (id,action,created_at) ON audit_logs",
                "SELECT (id,status) ON pending_actions",
            ):
                connection.execute(sql.SQL("GRANT " + grants + " TO {}").format(identity))
        else:
            for grants in (
                "SELECT, UPDATE ON products",
                "SELECT, INSERT, UPDATE ON pending_actions, reviewer_live_budget",
                "SELECT, INSERT ON ledger_entries, audit_logs",
            ):
                connection.execute(sql.SQL("GRANT " + grants + " TO {}").format(identity))
        connection.execute(sql.SQL("ALTER ROLE {} IN DATABASE {} SET statement_timeout = '8s'").format(identity, identity))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--approve-fresh-demo-databases", action="store_true")
    parser.add_argument("--connection-name", required=True)
    parser.add_argument("--reviewers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--include-operations", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("../deploy/generated"))
    args = parser.parse_args()
    if not args.approve_fresh_demo_databases:
        parser.error("This command requires approval for a fresh demo instance.")
    if not re.fullmatch(r"[a-z][a-z0-9-]+:asia-south1:vyaparvoice-demo-pg", args.connection_name):
        parser.error("Use the approved Mumbai demo instance connection name.")
    admin = make_url(os.environ["VYAPARVOICE_PROVISION_DSN"])
    if admin.host not in {"127.0.0.1", "localhost"} or admin.port in (None, 5432):
        parser.error("Use the approved Cloud SQL Auth Proxy on a distinct loopback port.")

    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    accounts, codes = {}, {}
    try:
        for index in range(1, args.reviewers + 1):
            name = f"vv_review_{index:02}"
            code = secrets.token_urlsafe(32)
            password = secrets.token_urlsafe(32)
            provision(admin, name, password, False)
            url = f"postgresql+psycopg://{name}:{password}@/{name}?host=/cloudsql/{args.connection_name}&connect_timeout=5"
            accounts[hashlib.sha256(code.encode()).hexdigest()] = url
            codes[name] = code
        write_private(args.output / "reviewer-accounts.json", json.dumps(accounts))
        write_private(args.output / "review-codes.json", json.dumps(codes))
        if args.include_operations:
            name = "vv_ops_demo"
            password = secrets.token_urlsafe(32)
            provision(admin, name, password, True)
            write_private(args.output / "ops-database.txt",
                          f"postgresql+psycopg://{name}:{password}@/{name}?host=/cloudsql/{args.connection_name}&connect_timeout=5")
            write_private(args.output / "ops-token.txt", secrets.token_urlsafe(40))
    except (psycopg.Error, subprocess.SubprocessError) as error:
        raise SystemExit(f"Provisioning stopped ({type(error).__name__}). Inspect the fresh demo instance before retrying.") from None
    print("Synthetic databases initialized. Review codes and secret inputs were written to the requested private directory.")


if __name__ == "__main__":
    main()
