# Runbook: RDP Brute Force (T1110 / T1021.001)
Trigger: many failed 4625 logons then a 4624 success from an external IP.
Triage: check source IP reputation, geo, and whether MFA is enforced.
Response: block source IP, disable/enforce-reset the targeted account, enable network-level auth.
False positives: a user repeatedly mistyping a password from a known corporate IP.
