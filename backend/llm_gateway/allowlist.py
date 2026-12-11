"""Strict upstream endpoint allowlisting for the dual-homed LLM gateway."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

ProviderName = Literal["ollama", "gemini"]

OLLAMA_ALLOWED_HOSTS: frozenset[str] = frozenset(
    {"host.docker.internal", "localhost", "127.0.0.1", "ollama"}
)
GEMINI_ALLOWED_HOSTS: frozenset[str] = frozenset({"generativelanguage.googleapis.com"})


class GatewayAllowlistError(RuntimeError):
    """Raised when an upstream URL violates the active endpoint allowlist."""


def _normalize_origin(raw_url: str) -> tuple[str, str, int]:
    """Parse a base URL and return canonical `(scheme, host, port)` or fail closed."""
    parsed = urlsplit(raw_url.strip())
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"}:
        raise GatewayAllowlistError(f"Unsupported URL scheme: {scheme!r}")
    if parsed.username is not None or parsed.password is not None:
        raise GatewayAllowlistError("Credentials in upstream URL are forbidden")
    if not parsed.hostname:
        raise GatewayAllowlistError("Upstream URL missing hostname")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise GatewayAllowlistError(
            f"Base origin must not include path, query, or fragment: {raw_url!r}"
        )
    try:
        port = parsed.port
    except ValueError as exc:
        raise GatewayAllowlistError(f"Invalid port in upstream URL: {raw_url!r}") from exc
    resolved_port = port if port is not None else (443 if scheme == "https" else 80)
    return scheme, parsed.hostname.lower(), resolved_port


@dataclass(frozen=True, slots=True)
class EndpointAllowlist:
    """Allowlist permitting outbound calls to exactly one configured model origin."""

    provider: ProviderName
    scheme: str
    host: str
    port: int

    @property
    def origin(self) -> str:
        """Return canonical `scheme://host:port` origin string."""
        return f"{self.scheme}://{self.host}:{self.port}"

    @classmethod
    def from_provider(
        cls,
        provider: ProviderName,
        ollama_base_url: str,
        gemini_base_url: str,
    ) -> EndpointAllowlist:
        """Validate and lock the allowlist to the single configured provider endpoint."""
        if provider == "ollama":
            scheme, host, port = _normalize_origin(ollama_base_url)
            if host not in OLLAMA_ALLOWED_HOSTS:
                raise GatewayAllowlistError(
                    f"Ollama host {host!r} is outside allowed local/host targets"
                )
            return cls(provider="ollama", scheme=scheme, host=host, port=port)

        if provider == "gemini":
            scheme, host, port = _normalize_origin(gemini_base_url)
            if scheme != "https" or host not in GEMINI_ALLOWED_HOSTS or port != 443:
                raise GatewayAllowlistError(
                    "Gemini endpoint must be https://generativelanguage.googleapis.com:443"
                )
            return cls(provider="gemini", scheme=scheme, host=host, port=port)

        raise GatewayAllowlistError(f"Unsupported provider: {provider!r}")

    def assert_allowed(self, target_url: str) -> str:
        """Verify `target_url` targets the active allowlisted origin only."""
        parsed = urlsplit(target_url.strip())
        scheme = parsed.scheme.lower()
        if parsed.username is not None or parsed.password is not None:
            raise GatewayAllowlistError("Credentials in request URL are forbidden")
        if not parsed.hostname:
            raise GatewayAllowlistError("Request URL missing hostname")
        try:
            port = parsed.port
        except ValueError as exc:
            raise GatewayAllowlistError(f"Invalid port in request URL: {target_url!r}") from exc
        resolved_port = port if port is not None else (443 if scheme == "https" else 80)
        if (scheme, parsed.hostname.lower(), resolved_port) != (
            self.scheme,
            self.host,
            self.port,
        ):
            raise GatewayAllowlistError(
                f"Blocked outbound request to non-allowlisted target {target_url!r}; "
                f"only {self.origin} is permitted"
            )
        return target_url

    def build_url(self, relative_path: str) -> str:
        """Build and verify an upstream URL for a fixed relative API path."""
        cleaned = relative_path.strip()
        if (
            not cleaned.startswith("/")
            or cleaned.startswith("//")
            or "://" in cleaned
            or "@" in cleaned
            or "?" in cleaned
            or "#" in cleaned
            or ".." in cleaned.split("/")
        ):
            raise GatewayAllowlistError(f"Unsafe relative upstream path: {relative_path!r}")
        candidate = f"{self.origin}{cleaned}"
        return self.assert_allowed(candidate)
