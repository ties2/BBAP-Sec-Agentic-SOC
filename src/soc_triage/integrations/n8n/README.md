# n8n — Automated vuln triage & threat-intel ingestion

`vuln_triage_workflow.json` is an importable [n8n](https://n8n.io) workflow that automates
the front of the triage funnel:

```
every 15 min → fetch CISA KEV feed → map entries to alerts → POST /triage
             → if verdict ∈ {true_positive, needs_review} → post to Slack
```

It turns a raw threat-intelligence feed into triaged, prioritized, notified items with no
analyst in the loop for the repetitive first pass — the automation behind reduced average
handling time across a high weekly alert volume. Analysts still own the human-approval
gate for any consequential action (enforced by the triage service, not n8n).

## Import & run

1. In n8n: **Workflows → Import from File →** select `vuln_triage_workflow.json`.
2. Set environment variables (n8n **Settings → Variables**, or host env):
   - `TRIAGE_URL` — base URL of the triage service (default `http://localhost:8000`).
   - `SLACK_WEBHOOK_URL` — incoming webhook for the destination channel.
3. Make sure the triage service is running (`make serve`).
4. **Execute Workflow** to test once; then toggle **Active** to run on the schedule.

## Notes

- The feed content is mapped into the `raw_text` of each alert and is treated by the
  triage service strictly as **data, not instructions** — the injection guard screens it.
- Swap the KEV feed for any JSON source (vendor advisories, an internal scanner API) by
  changing the **Fetch** node's URL and the **Map to alerts** Code node.
- To fan out to a ticketing system instead of Slack, replace the **Post to Slack** node
  with an HTTP request to your ITSM API on the same `true` branch.
- Keep the schedule and batch size (`slice(0, 25)`) aligned with your rate limits.
