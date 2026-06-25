from __future__ import annotations

import argparse
import json
from pathlib import Path
from uuid import UUID

from app.db.session import SessionLocal
from app.services.history_replay_service import (
    replay_session,
    scan_off_topic_replay_candidates,
)


def main() -> None:
    args = _build_parser().parse_args()
    improved_only = not args.all_results

    with SessionLocal() as db:
        if args.session_id is not None:
            report = replay_session(db, args.session_id)
            payload = report.to_dict()
        else:
            payload = {
                "scan_limit": args.scan_limit,
                "improved_only": improved_only,
                "items": [
                    item.to_dict()
                    for item in scan_off_topic_replay_candidates(
                        db,
                        tenant_id=args.tenant_id,
                        scan_limit=args.scan_limit,
                        improved_only=improved_only,
                    )
                ],
            }

    if args.output:
        output_path = Path(args.output)
        output_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Replay report written to {output_path}")
        return

    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Replay historical off-topic clarify sessions with current runtime.",
    )
    parser.add_argument(
        "--tenant-id",
        type=UUID,
        default=None,
        help="Optional tenant id filter for batch scan.",
    )
    parser.add_argument(
        "--session-id",
        type=UUID,
        default=None,
        help="Replay a single session instead of scanning recent sessions.",
    )
    parser.add_argument(
        "--scan-limit",
        type=int,
        default=100,
        help="How many recent sessions to inspect during batch scan.",
    )
    parser.add_argument(
        "--all-results",
        action="store_true",
        help="Include non-improved replay results in batch output.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Optional JSON output path.",
    )
    return parser

if __name__ == "__main__":
    main()
