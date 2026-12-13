"""Server-side OAuth-style scope enforcement for `mock_gmail_mcp` (fail-closed)."""

from __future__ import annotations

from collections.abc import Sequence

VALID_SCOPES: frozenset[str] = frozenset({"read", "draft", "send"})
DEFAULT_SCOPES: frozenset[str] = frozenset({"read", "draft"})

TOOL_REQUIRED_SCOPE: dict[str, str] = {
    "read_message": "read",
    "search": "read",
    "list_threads": "read",
    "create_draft": "draft",
    "send_email": "send",
    "propose_meeting": "send",
}


class ScopeError(PermissionError):
    """Raised when an unknown scope is configured or a tool lacks its required scope."""


def parse_scopes(raw: str | Sequence[str] | None) -> frozenset[str]:
    """Parse configured scopes and fail closed on any unknown scope token."""
    if raw is None:
        return DEFAULT_SCOPES
    tokens = [part.strip().lower() for part in raw.split(",")] if isinstance(raw, str) else [
        str(part).strip().lower() for part in raw
    ]
    cleaned = [tok for tok in tokens if tok]
    if not cleaned:
        raise ScopeError("At least one valid OAuth scope must be configured")
    unknown = sorted(set(cleaned) - VALID_SCOPES)
    if unknown:
        raise ScopeError(f"Unknown OAuth scope(s) rejected fail-closed: {unknown}")
    return frozenset(cleaned)


def required_scope_for(tool_name: str) -> str:
    """Return required scope for `tool_name` or fail closed if tool is unknown."""
    scope = TOOL_REQUIRED_SCOPE.get(tool_name)
    if scope is None:
        raise ScopeError(f"Unknown tool rejected fail-closed: {tool_name!r}")
    return scope


def assert_tool_scope(tool_name: str, granted_scopes: frozenset[str]) -> str:
    """Verify `granted_scopes` includes the scope required by `tool_name`."""
    unknown = sorted(granted_scopes - VALID_SCOPES)
    if unknown:
        raise ScopeError(f"Invalid granted scope(s) present: {unknown}")
    req = required_scope_for(tool_name)
    if req not in granted_scopes:
        raise ScopeError(
            f"Tool '{tool_name}' requires scope '{req}'; granted scopes={sorted(granted_scopes)}"
        )
    return req
