"""Threat-intel enrichment. Offline-safe: returns MOCK verdicts when no API key.

Real providers (all have free tiers): VirusTotal, AbuseIPDB, AlienVault OTX.
Keep network calls behind a timeout and never let enrichment failure crash triage.
"""

from __future__ import annotations

import httpx

from soc_triage.config import settings
from soc_triage.utils.logger import get_logger

logger = get_logger("threat_intel")


def _mock(indicator: str) -> dict:
    # Deterministic pseudo-score so the demo/evals are reproducible offline.
    score = (sum(map(ord, indicator)) % 100) / 100.0
    return {
        "indicator": indicator,
        "malicious_score": round(score, 2),
        "source": "mock",
    }


def lookup_ip(ip: str) -> dict:
    if settings.offline_mode or not settings.abuseipdb_api_key:
        return _mock(ip)
    try:
        r = httpx.get(
            "https://api.abuseipdb.com/api/v2/check",
            params={"ipAddress": ip, "maxAgeInDays": 90},
            headers={"Key": settings.abuseipdb_api_key, "Accept": "application/json"},
            timeout=5.0,
        )
        r.raise_for_status()
        data = r.json()["data"]
        return {
            "indicator": ip,
            "malicious_score": data["abuseConfidenceScore"] / 100.0,
            "source": "abuseipdb",
        }
    except Exception as e:  # enrichment must degrade gracefully
        logger.warning("AbuseIPDB lookup failed for %s: %s", ip, e)
        return _mock(ip)


def lookup_hash(file_hash: str) -> dict:
    if settings.offline_mode or not settings.vt_api_key:
        return _mock(file_hash)
    try:
        r = httpx.get(
            f"https://www.virustotal.com/api/v3/files/{file_hash}",
            headers={"x-apikey": settings.vt_api_key},
            timeout=5.0,
        )
        r.raise_for_status()
        stats = r.json()["data"]["attributes"]["last_analysis_stats"]
        total = max(1, sum(stats.values()))
        return {
            "indicator": file_hash,
            "malicious_score": stats.get("malicious", 0) / total,
            "source": "virustotal",
        }
    except Exception as e:
        logger.warning("VirusTotal lookup failed for %s: %s", file_hash, e)
        return _mock(file_hash)
