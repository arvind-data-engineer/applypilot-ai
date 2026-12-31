"""SSRF-safe URL validation and HTML fetching for user-provided job URLs.

Security controls:
- HTTP and HTTPS schemes only.
- No credentials in URLs.
- Hostnames must resolve only to globally routable, public IP addresses.
- Loopback, private, link-local, multicast, reserved, unspecified and
  IPv4-mapped private IPv6 addresses are rejected.
- Every redirect target is revalidated before it is requested.
- DNS answers are pinned: the HTTP request connects directly to a validated
  IP address. The original hostname is kept in the HTTP Host header and in
  the TLS SNI and certificate check. The hostname is not resolved a second
  time for the connection, so a DNS answer that changes after validation
  (DNS rebinding) cannot redirect the request to another address.
- Request timeout, redirect limit, response size limit and content-type checks.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urljoin, urlsplit

import httpx

USER_AGENT = "ApplyPilotAI/0.1 (local job import; +https://localhost)"
MAX_REDIRECTS = 5
MAX_BYTES = 2_000_000
TIMEOUT_SECONDS = 10.0
CHUNK_SIZE = 32 * 1024

REDIRECT_STATUSES = {301, 302, 303, 307, 308}
ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}
BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata",
    "metadata.google.internal",
    "instance-data",
    "metadata.azure.internal",
}
BLOCKED_HOSTNAME_SUFFIXES = (".localhost", ".local", ".internal", ".localdomain")

Resolver = Callable[..., list[Any]]


class UrlSafetyError(Exception):
    """Safe URL fetch failure. Messages never include internal network details."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _error(code: str, message: str) -> UrlSafetyError:
    return UrlSafetyError(code, message)


def validate_http_url(url: str) -> tuple[str, str, int]:
    """Check basic URL syntax. Return (scheme, hostname, port)."""
    if not isinstance(url, str):
        raise _error("invalid_url", "The URL is not valid.")
    candidate = url.strip()
    if not candidate or len(candidate) > 2048:
        raise _error("invalid_url", "The URL is not valid.")
    if any(char.isspace() for char in candidate):
        raise _error("invalid_url", "The URL is not valid.")
    try:
        parts = urlsplit(candidate)
    except ValueError as exc:
        raise _error("invalid_url", "The URL is not valid.") from exc
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"}:
        raise _error(
            "unsupported_scheme", "Only HTTP and HTTPS URLs are allowed."
        )
    if parts.username or parts.password:
        raise _error("invalid_url", "URLs with credentials are not allowed.")
    hostname = (parts.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise _error("invalid_url", "The URL must include a hostname.")
    if len(hostname) > 253:
        raise _error("invalid_url", "The URL is not valid.")
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(BLOCKED_HOSTNAME_SUFFIXES):
        raise _error("blocked_host", "This host is not allowed.")
    try:
        port = parts.port
    except ValueError as exc:
        raise _error("invalid_url", "The URL port is not valid.") from exc
    if port is None:
        port = 443 if scheme == "https" else 80
    if not (1 <= port <= 65535):
        raise _error("invalid_url", "The URL port is not valid.")
    return scheme, hostname, port


def is_public_ip(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True only for globally routable unicast addresses."""
    if isinstance(address, ipaddress.IPv6Address):
        mapped = address.ipv4_mapped
        if mapped is not None:
            return is_public_ip(mapped)
        if address.sixtofour is not None and not is_public_ip(address.sixtofour):
            return False
        if address.teredo is not None:
            return False
        if address.is_site_local:
            return False
    if (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    ):
        return False
    return bool(address.is_global)


def _check_ip_literal(hostname: str) -> None:
    try:
        address = ipaddress.ip_address(hostname.strip("[]"))
    except ValueError:
        return
    if not is_public_ip(address):
        raise _error("blocked_address", "This address is not allowed.")


def resolve_public_addresses(
    hostname: str, port: int, resolver: Resolver | None = None
) -> list[str]:
    """Resolve a hostname and require all returned addresses to be public."""
    _check_ip_literal(hostname)
    resolve = resolver or socket.getaddrinfo
    try:
        infos = resolve(hostname, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError, UnicodeError) as exc:
        raise _error("dns_failure", "The host could not be resolved.") from exc
    except UrlSafetyError:
        raise
    if not infos:
        raise _error("dns_failure", "The host could not be resolved.")
    addresses: list[str] = []
    for info in infos:
        try:
            sockaddr = info[4]
            raw_address = sockaddr[0]
            address = ipaddress.ip_address(raw_address)
        except (IndexError, TypeError, ValueError) as exc:
            raise _error("dns_failure", "The host could not be resolved.") from exc
        if not is_public_ip(address):
            raise _error("blocked_address", "This address is not allowed.")
        addresses.append(str(address))
    return addresses


def _format_host(host: str) -> str:
    """Bracket IPv6 literals for use in a URL or Host header."""
    return f"[{host}]" if ":" in host else host


def _netloc(host: str, scheme: str, port: int) -> str:
    host_part = _format_host(host)
    default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    return host_part if default_port else f"{host_part}:{port}"


@dataclass(frozen=True)
class ValidatedTarget:
    """A validated URL and the public IP addresses chosen for the connection."""

    url: str
    scheme: str
    hostname: str
    port: int
    addresses: tuple[str, ...]


def resolve_validated_target(
    url: str, resolver: Resolver | None = None
) -> ValidatedTarget:
    """Validate URL syntax, hostname and all DNS answers. Do not connect."""
    scheme, hostname, port = validate_http_url(url)
    addresses = resolve_public_addresses(hostname, port, resolver)
    parts = urlsplit(url.strip())
    # Keep the original URL path/query but normalize the scheme and host.
    rebuilt = parts._replace(
        scheme=scheme,
        netloc=_netloc(hostname, scheme, port),
        fragment="",
    )
    return ValidatedTarget(
        url=rebuilt.geturl(),
        scheme=scheme,
        hostname=hostname,
        port=port,
        addresses=tuple(addresses),
    )


def validate_public_url(url: str, resolver: Resolver | None = None) -> str:
    """Validate URL syntax, hostname and resolved IP addresses."""
    return resolve_validated_target(url, resolver).url


def _pinned_request_parts(
    target: ValidatedTarget, address: str
) -> tuple[str, str, dict[str, str]]:
    """Build the connection URL, Host header and TLS SNI extension.

    The URL host is replaced by a validated public IP address, so the HTTP
    client does not resolve the hostname again. The Host header keeps the
    original hostname for HTTP virtual hosting. The ``sni_hostname`` extension
    keeps the original hostname for TLS SNI and certificate verification.
    """
    parts = urlsplit(target.url)
    pinned_url = parts._replace(
        netloc=_netloc(address, target.scheme, target.port)
    ).geturl()
    host_header = _netloc(target.hostname, target.scheme, target.port)
    extensions = {"sni_hostname": target.hostname}
    return pinned_url, host_header, extensions


def _default_client(timeout: float) -> httpx.Client:
    return httpx.Client(
        follow_redirects=False,
        timeout=httpx.Timeout(timeout),
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9",
        },
        trust_env=False,
    )


def fetch_url_html(
    url: str,
    *,
    resolver: Resolver | None = None,
    client: httpx.Client | None = None,
    max_redirects: int = MAX_REDIRECTS,
    max_bytes: int = MAX_BYTES,
    timeout: float = TIMEOUT_SECONDS,
) -> tuple[str, str]:
    """Fetch an HTML page safely. Return (final_url, html_text).

    Redirect destinations are validated before each new request. Every
    request connects to the IP address validated for that hop.
    """
    target = resolve_validated_target(url, resolver)
    current_url = target.url
    owns_client = client is None
    active_client = client or _default_client(timeout)
    try:
        for redirect_count in range(max_redirects + 1):
            pinned_url, host_header, extensions = _pinned_request_parts(
                target, target.addresses[0]
            )
            try:
                with active_client.stream(
                    "GET",
                    pinned_url,
                    headers={
                        "Accept-Encoding": "identity",
                        "Host": host_header,
                    },
                    extensions=extensions,
                ) as response:
                    if response.status_code in REDIRECT_STATUSES:
                        location = response.headers.get("location")
                        if not location:
                            raise _error("fetch_failed", "The page could not be fetched.")
                        if redirect_count >= max_redirects:
                            raise _error(
                                "too_many_redirects", "The page redirected too many times."
                            )
                        next_url = urljoin(current_url, location)
                        target = resolve_validated_target(next_url, resolver)
                        current_url = target.url
                        continue

                    if response.status_code != 200:
                        raise _error(
                            "fetch_failed",
                            "The page could not be fetched.",
                        )

                    content_type = response.headers.get("content-type", "")
                    media_type = content_type.split(";", 1)[0].strip().lower()
                    if media_type not in ALLOWED_CONTENT_TYPES:
                        raise _error(
                            "invalid_content_type",
                            "The page is not an HTML document.",
                        )

                    declared_length = response.headers.get("content-length")
                    if declared_length:
                        try:
                            if int(declared_length) > max_bytes:
                                raise _error(
                                    "response_too_large",
                                    "The page is too large to import.",
                                )
                        except ValueError:
                            pass

                    chunks: list[bytes] = []
                    total = 0
                    for chunk in response.iter_bytes(chunk_size=CHUNK_SIZE):
                        total += len(chunk)
                        if total > max_bytes:
                            raise _error(
                                "response_too_large",
                                "The page is too large to import.",
                            )
                        chunks.append(chunk)
                    encoding = response.encoding or "utf-8"
                    raw = b"".join(chunks)
                    try:
                        html_text = raw.decode(encoding, errors="replace")
                    except LookupError:
                        html_text = raw.decode("utf-8", errors="replace")
                    return current_url, html_text
            except UrlSafetyError:
                raise
            except httpx.TimeoutException as exc:
                raise _error("timeout", "The page took too long to respond.") from exc
            except httpx.HTTPError as exc:
                raise _error("fetch_failed", "The page could not be fetched.") from exc
        raise _error("too_many_redirects", "The page redirected too many times.")
    finally:
        if owns_client:
            active_client.close()
