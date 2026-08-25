"""Extract indicators of compromise (IOCs) from free-text alerts."""

from __future__ import annotations

import re

_IPV4 = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b"
)
_DOMAIN = re.compile(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.IGNORECASE)
_SHA256 = re.compile(r"\b[a-f0-9]{64}\b", re.IGNORECASE)
_MD5 = re.compile(r"\b[a-f0-9]{32}\b", re.IGNORECASE)
_URL = re.compile(r"https?://[^\s\"'>]+", re.IGNORECASE)


def extract_iocs(text: str) -> dict[str, list[str]]:
    """Return de-duplicated IOCs grouped by type."""
    urls = _URL.findall(text)
    ips = _IPV4.findall(text)
    # Avoid double-counting IPs inside URLs as domains.
    domains = [d for d in _DOMAIN.findall(text) if not _IPV4.fullmatch(d)]
    return {
        "ipv4": sorted(set(ips)),
        "domain": sorted(set(domains)),
        "url": sorted(set(urls)),
        "sha256": sorted(set(m.lower() for m in _SHA256.findall(text))),
        "md5": sorted(
            {m.lower() for m in _MD5.findall(text) if not _SHA256.fullmatch(m)}
        ),
    }
