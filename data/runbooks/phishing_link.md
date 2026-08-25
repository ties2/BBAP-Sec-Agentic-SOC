# Runbook: Phishing Link Clicked (T1566)
Trigger: user clicked a URL flagged by mail security or proxy.
Triage: detonate URL in sandbox, check reputation, list other recipients of the same campaign.
Response: block domain, reset credentials if creds were entered, notify the user.
False positives: security-awareness test emails and internal marketing links.
