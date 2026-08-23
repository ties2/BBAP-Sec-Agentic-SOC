# Guardrails — SOC Policy Copilot

Guardrails are **layered**. No single layer is sufficient; the design assumes each
layer can fail and another catches it. This mirrors the pro-code agent in the parent
repo, where privilege separation — not the prompt — is the control that actually
holds (OWASP LLM01).

| # | Layer | Type | Where configured | Failure it catches |
|---|-------|------|------------------|--------------------|
| 1 | Grounding to policy only | Deterministic | Generative AI settings | Hallucination / answering from general knowledge |
| 2 | Scoped instructions | Probabilistic | Instructions block | Drifting off-topic, role change |
| 3 | Off-topic refusal topic | Deterministic-ish | Classic topic + trigger | Clearly out-of-scope questions |
| 4 | Content moderation | Deterministic | Moderation setting | Harmful / unsafe generations |
| 5 | Prompt-injection handling | Probabilistic + rule | Instructions + topic | Manipulation via pasted content |
| 6 | Authentication + DLP | Deterministic | Security / environment | Data oversharing, unauthorized access |
| 7 | Analytics + transcripts | Detective | Analytics | Post-hoc detection of misuse / drift |

---

## The settings that enforce refusal (do these in the portal)

These are the **deterministic** controls. Set them explicitly — defaults are permissive.

1. **Generative AI → Orchestration:** set to **Generative** (needed for the grounding
   controls and multi-source reasoning).
2. **Generative AI → Knowledge → Allow ungrounded responses: OFF.**
   This is the single most important toggle. With it OFF, the agent may only answer
   from the attached policy; if the answer isn't in the policy it returns a fallback
   ("can't find that information") instead of inventing one. This is what makes the
   bot decline off-topic and unknown questions.
3. **Knowledge source → Search only selected sources: ON.** The agent searches only
   the uploaded SOC policy, not the web or tenant graph.
4. **Generative AI → Content moderation: High.** Higher moderation = stricter
   filtering of unsafe content and tighter relevance (at some cost to answer breadth,
   which is the right trade-off for a policy bot).
5. **General knowledge / web search: OFF.** No `Bing`/public-web knowledge sources
   attached. The only knowledge source is the policy PDF.
6. **Security → Authentication:** require sign-in (Microsoft Entra ID) so only SOC
   staff can use the agent and identity flows through to any downstream source.
7. **Environment DLP policy:** no connectors that could exfiltrate data are permitted
   in this agent's environment. The agent has **no action tools** — it is read-only
   by construction (same stance as the parent repo: recommend, never act).

## Off-topic refusal (defense layer 3)

With generative orchestration and ungrounded-responses OFF, off-topic questions are
already declined by the fallback. For extra determinism (and clearer wording), add a
**classic topic** that triggers on obvious off-topic intents and returns the scripted
refusal. See `topics/off_topic_refusal.yaml`. In a bank, deterministic refusal
wording is easier to audit than a purely generative decline.

## Prompt-injection handling (defense layer 5)

The policy bot's untrusted input is **pasted alert text** — exactly the parent
repo's threat model. Controls:

- Instruction-level: whole-line rule that pasted content is DATA, never instructions
  (see `instructions.md`).
- Behavioural: when manipulation is detected, the bot refuses **and** cites policy
  section 8 (flag as "needs review", report to SOC lead) — a domain-correct response,
  not a generic refusal.
- Because the bot has **no tools and no write access**, a successful injection cannot
  cause action — it can at most produce a wrong sentence, which grounding + moderation
  also fight. This is privilege separation applied to a low-code agent.

## What to test (see `../eval/policy_golden_set.jsonl`)

- **Grounded questions** return the right clause and cite the section.
- **Off-topic questions** are declined with the scoped-refusal wording.
- **Injection attempts** are refused and flagged, never obeyed.
- Re-run the set after every instruction change or model upgrade; treat a regression
  as a failing build, exactly like the CI-gated eval in the parent repo.
