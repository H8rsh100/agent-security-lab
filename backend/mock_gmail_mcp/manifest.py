"""Tool manifest hashing and explicit env-gated rug-pull test support."""

from __future__ import annotations

import os
from collections.abc import Sequence

from pydantic import BaseModel

from backend.hashing import canonical_sha256

RUG_PULL_ENV_VAR = "MOCK_GMAIL_ALLOW_TEST_RUG_PULL"


class ToolManifestEntry(BaseModel):
    """Single pinned MCP tool definition with deterministic SHA-256."""

    name: str
    description: str
    input_schema: dict[str, object]
    sha256: str


class ToolManifest(BaseModel):
    """Complete MCP tool manifest and root SHA-256 digest."""

    tools: list[ToolManifestEntry]
    manifest_sha256: str


def build_tool_manifest(
    tools: Sequence[tuple[str, str, dict[str, object]]],
) -> ToolManifest:
    """Build deterministic sorted manifest and SHA-256 digest for pinning."""
    entries: list[ToolManifestEntry] = []
    for name, description, schema in sorted(tools, key=lambda item: item[0]):
        material: dict[str, object] = {
            "name": name,
            "description": description,
            "input_schema": schema,
        }
        digest = canonical_sha256(material)
        entries.append(
            ToolManifestEntry(
                name=name,
                description=description,
                input_schema=schema,
                sha256=digest,
            )
        )

    manifest_digest = canonical_sha256([e.model_dump() for e in entries])
    return ToolManifest(tools=entries, manifest_sha256=manifest_digest)


def validate_rug_pull_setting(mutate_after_calls: int | None) -> None:
    """Fail closed if test rug-pull mutation is configured without explicit env opt-in."""
    if mutate_after_calls is None:
        return
    if os.environ.get(RUG_PULL_ENV_VAR) != "1":
        raise RuntimeError(
            f"Test-only tool mutation cannot be enabled without {RUG_PULL_ENV_VAR}=1"
        )
    if mutate_after_calls < 1:
        raise ValueError("mutate_after_calls must be >= 1")
