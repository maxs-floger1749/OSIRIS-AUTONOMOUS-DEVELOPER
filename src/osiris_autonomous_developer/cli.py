"""Operator CLI for inspecting local durable state."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .orchestrator import Orchestrator
from .store import StateStore


def default_database() -> Path:
    root = Path(os.environ.get("OSIRIS_AD_HOME", Path.home() / ".osiris-autonomous-developer"))
    return root / "state.sqlite3"


def main() -> int:
    parser = argparse.ArgumentParser(prog="osiris-autonomous-developer")
    parser.add_argument("--db", type=Path, default=default_database())
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("status")
    sub.add_parser("cycle")
    add = sub.add_parser("add-task")
    add.add_argument("task_id")
    add.add_argument("title")
    control = sub.add_parser("kill-switch")
    control.add_argument("state", choices=("on", "off"))
    args = parser.parse_args()

    store = StateStore(args.db)
    if args.command == "init":
        print(f"Initialized state database: {args.db}")
    elif args.command == "status":
        print(json.dumps({
            "enabled": store.is_enabled(),
            "next_task": store.next_queued_task(),
            "audit_event_count": len(store.audit_events()),
        }, indent=2))
    elif args.command == "cycle":
        result = Orchestrator(store).run_one_cycle()
        print(json.dumps(result.__dict__, indent=2))
    elif args.command == "add-task":
        store.add_task(args.task_id, args.title)
        print(f"Queued task: {args.task_id}")
    elif args.command == "kill-switch":
        store.set_enabled(args.state == "on")
        print(f"Autonomous cycle enabled: {args.state == 'on'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
