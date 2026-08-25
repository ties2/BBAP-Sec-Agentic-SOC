"""Map alert signals to MITRE ATT&CK techniques (skeleton lookup)."""

from __future__ import annotations

# TODO: replace this toy map with the ATT&CK STIX bundle or a proper mapping model.
_KEYWORD_TO_TECHNIQUE = {
    "powershell": ("T1059.001", "Command and Scripting Interpreter: PowerShell"),
    "mimikatz": ("T1003", "OS Credential Dumping"),
    "rdp": ("T1021.001", "Remote Services: RDP"),
    "phish": ("T1566", "Phishing"),
    "scheduled task": ("T1053.005", "Scheduled Task"),
    "lsass": ("T1003.001", "LSASS Memory"),
}


def map_to_attack(text: str) -> list[dict[str, str]]:
    low = text.lower()
    hits = []
    for kw, (tid, name) in _KEYWORD_TO_TECHNIQUE.items():
        if kw in low:
            hits.append({"technique_id": tid, "name": name, "matched": kw})
    return hits
