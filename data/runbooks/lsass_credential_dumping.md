# Runbook: LSASS Credential Dumping (T1003.001)
Trigger: process access to lsass.exe by non-system tools (e.g. mimikatz, procdump).
Triage: confirm parent process, signer, and whether the host is a domain controller.
Response: isolate host, force credential reset for exposed accounts, hunt for lateral movement over RDP/SMB.
False positives: approved EDR/backup agents reading lsass. Check the allow-list first.
