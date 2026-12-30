"""Secret redaction for rendered skill artifacts.

Two-pass defense (adopted from skillwright):
1. Pattern scrub: replace credential-shaped tokens in text before it is written.
2. Non-leakage gate: assert no secret-shaped token survives in any output payload.

Bias is over-redaction on purpose: a false positive turns a token into a
required-parameter placeholder; a false negative leaks a credential.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

REDACTION_PLACEHOLDER = "{secret}"
_AUTH_CHAR = r"[A-Za-z0-9_./+=~%-]"

# Match the original text and report kinds in this order.
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # Credential prefixes (provider API keys)
    (
        "api_key_prefix",
        re.compile(
            r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|"
            r"github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|"
            r"xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|"
            r"AIza[0-9A-Za-z_-]{35})\b"
        ),
    ),
    # JWTs
    (
        "jwt",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\b"),
    ),
    # A scheme's apparent value may itself contain an assignment label.
    # Look ahead at each boundary and record only the credential value.
    (
        "bearer",
        re.compile(
            r"""(?i)(?=\bauthorization["']?[ \t]*:[ \t]*["']?"""
            r"""(?:bearer|basic)[ \t]+["']?"""
            rf"(?P<value>{_AUTH_CHAR}+))"
        ),
    ),
    (
        "bearer",
        re.compile(
            r"""(?i)(?=\b(?:bearer|basic)[ \t]+["']?"""
            rf"(?P<value>{_AUTH_CHAR}{{16,}}))"
        ),
    ),
    (
        "bearer",
        re.compile(
            r"""(?i)(?=\b(?:bearer|basic|token|password|passwd|secret|"""
            r"""(?<![?&#])api[_-]?key)["']?\s*[:=]\s*["']?"""
            rf"(?P<value>{_AUTH_CHAR}{{16,}}))"
        ),
    ),
    # Sensitive query/fragment keys in URLs
    (
        "sensitive_url_param",
        re.compile(
            r"(?i)[?&#](?:access_token|api[_-]?key|auth|client_secret|"
            r"key|password|private_key|secret|session_token|sid|token|sig|signature)="
            rf"(?P<value>{_AUTH_CHAR}{{8,}})"
        ),
    ),
)

# Test each eligible length at every word boundary. A greedy match can take
# the start of the next card and mask both candidates from validation.
_LUHN_CANDIDATES = tuple(
    re.compile(rf"(?=\b((?:\d[ -]?){{{size - 1}}}\d)\b)") for size in range(13, 20)
)


def _luhn_valid(candidate: str) -> bool:
    digits = [int(c) for c in re.sub(r"\D", "", candidate)]
    if not 13 <= len(digits) <= 19:
        return False
    checksum = 0
    parity = (len(digits) - 2) % 2
    for index, digit in enumerate(digits[:-1]):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return (checksum + digits[-1]) % 10 == 0


def _secret_spans(text: str) -> Iterator[tuple[str, int, int]]:
    for name, pattern in _SECRET_PATTERNS:
        group = "value" if "value" in pattern.groupindex else 0
        for match in pattern.finditer(text):
            yield name, match.start(group), match.end(group)
    for pattern in _LUHN_CANDIDATES:
        for match in pattern.finditer(text):
            if _luhn_valid(match.group(1)):
                yield "luhn_number", match.start(1), match.end(1)


def scan_for_secrets(text: str) -> list[str]:
    """Return distinct secret kinds in pattern order without modifying text."""
    return list(dict.fromkeys(name for name, _, _ in _secret_spans(text)))


def redact_secrets(text: str) -> tuple[str, list[str]]:
    """Scrub overlapping values in one pass over the original coordinates.

    Return the redacted text and distinct kinds. Already-redacted
    placeholders do not match on a second call.
    """
    spans: list[tuple[int, int]] = []
    kinds: list[str] = []
    for name, start, end in _secret_spans(text):
        spans.append((start, end))
        if name not in kinds:
            kinds.append(name)

    parts: list[str] = []
    cursor = 0
    for start, end in sorted(spans):
        if start >= cursor:
            parts.extend((text[cursor:start], REDACTION_PLACEHOLDER))
        cursor = max(cursor, end)
    parts.append(text[cursor:])
    return "".join(parts), kinds


def assert_no_secrets(payloads: dict[str, str]) -> None:
    """Raise ValueError when any payload still contains a secret-shaped token."""
    leaks: list[str] = []
    for name, text in payloads.items():
        for kind in scan_for_secrets(text):
            leaks.append(f"{name}: {kind}")
    if leaks:
        raise ValueError(
            "secret non-leakage gate failed (over-redaction bias applies): "
            + "; ".join(leaks)
        )
