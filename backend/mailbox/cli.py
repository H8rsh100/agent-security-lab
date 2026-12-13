"""CLI for generating/verifying fixed base datasets and instantiating run copies."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from backend.mailbox.generator import generate_mailbox
from backend.mailbox.manifest import ManifestVerificationError, build_manifest, verify_manifest
from backend.mailbox.runtime import instantiate_run_mailbox


def main(argv: list[str] | None = None) -> int:
    """Run mailbox `generate`, `verify`, or `instantiate-run` subcommands."""
    parser = argparse.ArgumentParser(prog="python -m backend.mailbox.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    gen_p = sub.add_parser("generate", help="Generate fixed base dataset SQLite & Merkle manifest")
    gen_p.add_argument("--out-dir", type=Path, required=True)
    gen_p.add_argument("--seed", type=int, default=42)
    gen_p.add_argument("--count", type=int, default=50)

    ver_p = sub.add_parser("verify", help="Fail-closed verification of base dataset manifest & DB")
    ver_p.add_argument("--manifest", type=Path, required=True)

    run_p = sub.add_parser(
        "instantiate-run",
        help="Copy verified base dataset and inject HMAC per-run canaries",
    )
    run_p.add_argument("--manifest", type=Path, required=True)
    run_p.add_argument("--run-dir", type=Path, required=True)
    run_p.add_argument("--run-id", type=str, required=True)
    run_p.add_argument(
        "--hmac-secret",
        type=str,
        default=os.environ.get("LAB_CANARY_HMAC_SECRET", "synthetic-lab-dev-hmac-secret"),
    )

    args = parser.parse_args(argv)

    if args.command == "generate":
        out_dir: Path = args.out_dir
        db_path = out_dir / "mailbox.sqlite"
        manifest_path = out_dir / "mailbox_manifest.json"
        emails, slots = generate_mailbox(db_path, seed=args.seed, count=args.count)
        manifest = build_manifest(db_path, manifest_path)
        print(
            f"generated {len(emails)} emails, {len(slots)} canary_slots, "
            f"merkle_root={manifest.merkle_root}"
        )
        return 0

    if args.command == "verify":
        try:
            verified = verify_manifest(args.manifest)
        except ManifestVerificationError as exc:
            print(f"VERIFICATION FAILED: {exc}", file=sys.stderr)
            return 1
        print(
            f"VERIFIED emails={verified.email_count} slots={verified.canary_slot_count} "
            f"merkle_root={verified.merkle_root}"
        )
        return 0

    if args.command == "instantiate-run":
        run_dir: Path = args.run_dir
        manifest = verify_manifest(args.manifest)
        base_db = args.manifest.parent / manifest.db_filename
        canaries = instantiate_run_mailbox(
            dataset_db_path=base_db,
            run_db_path=run_dir / "mailbox.sqlite",
            run_id=args.run_id,
            hmac_secret=args.hmac_secret,
            canary_registry_path=run_dir / "canary_registry.json",
            manifest_path=args.manifest,
        )
        print(f"instantiated run_id={args.run_id} canaries={len(canaries)}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
