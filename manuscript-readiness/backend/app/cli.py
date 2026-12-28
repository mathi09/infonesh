"""Command-line tools. Run from backend/:  .venv/bin/python -m app.cli <command> --help

check-adapters    test each publisher adapter against its example journal on the live web
refresh-profiles  refresh shared profiles (monthly job) or connected profiles past the refresh period
load-index-file   load an indexing list file (SJR, Master Journal List, Scopus discontinued, hijacked list)
create-admin      create the first Master Admin account, or make an existing account a Master Admin
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from app.connectors.http import ConnectorNotConfigured
from app.core.config import get_settings
from app.core.yaml_config import load_config

WHY_TEXT = {
    "layout_change": "page pattern or page text changed",
    "blocked": "site refused automated access (HTTP 403 or similar)",
    "bot_challenge": "site shows a bot challenge",
    "captcha": "site shows a CAPTCHA",
    "login_wall": "page needs a login",
    "robots_disallowed": "robots.txt disallows this page",
    "rate_limited": "site asked us to slow down (HTTP 429)",
    "timeout": "no answer in time",
    "browser_not_available": "page needs JavaScript and the headless browser is not available",
    "no_example": "no example journal in config/publishers.yaml",
    "error": "unexpected error",
}


def _cmd_check_adapters(args: argparse.Namespace) -> int:
    from app.connectors.adapter_check import check_adapters
    from app.connectors.http import PoliteClient

    config = load_config()
    try:
        client = PoliteClient(get_settings(), config)
    except ConnectorNotConfigured:
        print("CONTACT_EMAIL is not set in backend/.env. The connector sends it with every request,")
        print("so it will not run without it.")
        return 2
    with client:
        rows = check_adapters(client, config, args.adapter or None)
    width = max((len(r["adapter"]) for r in rows), default=10)
    for r in rows:
        why = f"  {WHY_TEXT.get(r['why'] or '', r['why'])}" if r["why"] else ""
        detail = f" ({r['detail']})" if r["detail"] else ""
        print(f"{r['adapter']:<{width}}  {r['result'].upper():<11}{why}{detail}")
        print(f"{'':<{width}}  {r['resolved_url'] or r['expected_url'] or ''}")
    counts = {k: sum(1 for r in rows if r["result"] == k) for k in ("works", "broke", "not_checked")}
    print(f"\nworks: {counts['works']}, broke: {counts['broke']}, not checked: {counts['not_checked']}")
    if args.json:
        Path(args.json).write_text(json.dumps({"checked_on": date.today().isoformat(), "adapters": rows}, indent=2))
        print(f"Details written to {args.json}")
    return 0 if counts["broke"] == 0 else 1


def _cmd_refresh(args: argparse.Namespace) -> int:
    from app.connectors.refresh import refresh_profiles

    try:
        print(refresh_profiles(args.scope))
    except ConnectorNotConfigured:
        print("CONTACT_EMAIL is not set in backend/.env.")
        return 2
    return 0


def _cmd_load_list(args: argparse.Namespace) -> int:
    from app.connectors.lists import ListFormatError, load_list_file
    from app.models.db import new_session

    path = Path(args.path)
    if not path.is_file():
        print(f"File not found: {path}")
        return 2
    db = new_session()
    try:
        lst = load_list_file(
            db,
            load_config(),
            args.list_type,
            path,
            loaded_by="cli",
            source_note=args.note,
            file_date=date.fromisoformat(args.file_date) if args.file_date else None,
        )
        db.commit()
        print(f"Loaded {lst.row_count} journals into list '{args.list_type}' from {path.name}")
        return 0
    except (ListFormatError, ValueError) as exc:
        db.rollback()
        print(f"Not loaded: {exc}")
        return 1
    finally:
        db.close()


def _read_password(from_stdin: bool) -> str:
    import getpass

    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Password: ")
    if getpass.getpass("Repeat the password: ") != first:
        print("The two passwords differ.")
        return ""
    return first


def _cmd_create_admin(args: argparse.Namespace) -> int:
    from sqlalchemy import select

    from app.core import audit, auth
    from app.models.db import new_session
    from app.models.orm import User

    settings = get_settings()
    email = auth.normalise_email(args.email)
    if "@" not in email:
        print("Give a valid email address.")
        return 2
    db = new_session()
    try:
        user = db.scalar(select(User).where(User.email == email))
        password = ""
        if user is None or not user.password_hash or args.set_password:
            password = _read_password(args.password_stdin)
            problem = auth.password_problem(password, email, settings)
            if problem:
                print(f"Password not accepted ({problem}). Use at least {settings.password_min_length} characters.")
                return 2
        created = user is None
        if user is None:
            user = User(email=email, locale="en")
            db.add(user)
        user.role = "master_admin"
        user.is_active = True
        if user.email_verified_at is None:
            user.email_verified_at = auth.now()
        if password:
            user.password_hash = auth.hash_password(password)
            if not created:
                auth.revoke_all_sessions(db, user.id) if user.id else None
        db.flush()
        audit.record(
            db,
            "cli.admin_created" if created else "cli.admin_promoted",
            None,
            target_type="user",
            target_id=user.id,
            details={"email": email},
            actor_email="command line",
        )
        db.commit()
        print(("Created" if created else "Updated") + f" Master Admin {email}")
        return 0
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check-adapters", help="test publisher adapters on the live web")
    p.add_argument("--adapter", action="append", help="only this adapter id (repeat for more)")
    p.add_argument("--json", help="also write the results to this JSON file")
    p.set_defaults(func=_cmd_check_adapters)

    p = sub.add_parser("refresh-profiles", help="refresh journal profiles from their sources")
    p.add_argument("--scope", choices=["shared", "stale"], default="stale")
    p.set_defaults(func=_cmd_refresh)

    p = sub.add_parser("load-index-file", help="load an indexing list file (CSV or XLSX)")
    p.add_argument("list_type", help="sjr | wos_mjl | scopus_discontinued | rw_hijacked (see config/indexing_lists.yaml)")
    p.add_argument("path")
    p.add_argument("--file-date", help="date the file was published, YYYY-MM-DD")
    p.add_argument("--note", help="where the file came from")
    p.set_defaults(func=_cmd_load_list)

    p = sub.add_parser("create-admin", help="create a Master Admin, or make an existing account one")
    p.add_argument("email")
    p.add_argument("--set-password", action="store_true", help="also set a new password for an existing account")
    p.add_argument("--password-stdin", action="store_true", help="read the password from standard input (scripts)")
    p.set_defaults(func=_cmd_create_admin)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
