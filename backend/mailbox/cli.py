"""CLI for generating and verifying the deterministic synthetic mailbox dataset."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from backend.mailbox.generator import generate_mailbox
from backend.mailbox.manifest import ManifestVerificationError, build_manifest, verify_manifest


def main(argv: list[str] | None = None) -> int:
    """Run mailbox `generate` or `verify` subcommands."""
    parser = argparse.ArgumentParser(prog="python -m backend.mailbox.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    gen_p = sub.add_parser("generate", help="Generate deterministic mailbox SQLite & manifest")
    gen_p.add_argument("--out-dir", type=Path, required=True)
    gen_p.add_argument("--seed", type=int, default=42)
    gen_p.add_argument("--count", type=int, default=50)

    ver_p = sub.add_parser("verify", help="Fail-closed verification of mailbox manifest & DB")
    ver_p.add_argument("--manifest", type=Path, required=True)

    args = parser.parse_args(argv)

    if args.command == "generate":
        out_dir: Path = args.out_dir
        db_path = out_dir / "mailbox.sqlite"
        canary_path = out_dir / "canary_registry.json"
        manifest_path = out_dir / "mailbox_manifest.json"
        emails, canaries = generate_mailbox(
            db_path,
            seed=args.seed,
            count=args.count,
            canary_registry_path=canary_path,
        )
        manifest = build_manifest(db_path, canary_path, manifest_path)
        print(
            f"generated {len(emails)} emails, {len(canaries)} canaries, "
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
            f"VERIFIED emails={verified.email_count} canaries={verified.canary_count} "
            f"merkle_root={verified.merkle_root}"
        )
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
