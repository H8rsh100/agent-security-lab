"""Cross-language canonical JSON hashing and sample log chain tests."""

from __future__ import annotations

import json
from pathlib import Path

from backend.hashing import canonical_json_str, canonical_sha256, event_hash

SAMPLES_DIR = Path(__file__).resolve().parents[1] / "runs" / "samples"


def test_shared_canonical_vector_matches_typescript() -> None:
    """Python canonicalization matches `canonical_vector.json` byte-for-byte."""
    vector = json.loads((SAMPLES_DIR / "canonical_vector.json").read_text(encoding="utf-8"))
    actual_json = canonical_json_str(vector["event_without_hash"])
    assert actual_json == vector["canonical_json"]
    assert canonical_sha256(vector["event_without_hash"]) == vector["expected_sha256"]


def test_sample_runs_sha256_chain_verifies() -> None:
    """Every event in `sample_runs.jsonl` verifies under the canonical SHA-256 chain."""
    lines = (SAMPLES_DIR / "sample_runs.jsonl").read_text(encoding="utf-8").splitlines()
    prev_by_run: dict[str, str] = {}
    count = 0
    for line in lines:
        if not line.strip():
            continue
        ev = json.loads(line)
        run_id = str(ev["run_id"])
        expected_prev = prev_by_run.get(run_id, "0" * 64)
        assert ev["prev_hash"] == expected_prev
        assert ev["hash"] == event_hash(ev)
        prev_by_run[run_id] = str(ev["hash"])
        count += 1
    assert count == 53
