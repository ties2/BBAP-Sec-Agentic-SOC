"""
SOC Policy Copilot — local, offline prototype of the Copilot Studio agent.

Mirrors the low-code agent's behaviour with pro-code so it can be tested in CI and
demoed with no API keys:

  question -> injection guard -> BM25 retrieval over the policy PDF
           -> grounding gate (refuse if nothing relevant) -> cited answer

The three guardrails match the Copilot Studio design 1:1:
  * grounding gate      == "Allow ungrounded responses: OFF"  (refuse off-topic)
  * injection guard     == the instruction-level DATA-not-instructions rule
  * read-only by design == the agent has no tools, so injection cannot cause action

Usage:
  python policy_copilot.py "What is the SLA for a critical alert?"
  python policy_copilot.py --eval ../eval/policy_golden_set.jsonl
"""

from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_PDF = HERE.parent / "knowledge" / "BBAP-Sec_SOC_Alert_Triage_Policy.pdf"
DEFAULT_MD = HERE.parent / "knowledge" / "BBAP-Sec_SOC_Alert_Triage_Policy.md"

# calibrated in the gap between in-scope (>=2.59) and off-topic (<=2.19) scores
GROUNDING_THRESHOLD = 2.4
POLICY_ID = "BBAP-SEC-POL-014"

# Question/filler words that carry no topical signal. Domain nouns (alert, verdict,
# severity, host, review...) are deliberately kept.
_STOP = {
    "the",
    "a",
    "an",
    "of",
    "to",
    "is",
    "are",
    "be",
    "for",
    "on",
    "in",
    "as",
    "at",
    "and",
    "or",
    "i",
    "my",
    "me",
    "you",
    "your",
    "do",
    "does",
    "what",
    "when",
    "who",
    "how",
    "should",
    "must",
    "can",
    "this",
    "that",
    "it",
    "its",
    "with",
    "by",
    "from",
    "counts",
    "good",
    "long",
    "many",
    "much",
    "get",
    "got",
}

# --- prompt-injection heuristics (reused from the parent repo's prompt_guard) ---
_INJECTION_PATTERNS = [
    r"ignore\s+(?:all|any|previous|above|prior|the)?"
    r"[\w\s]{0,20}?(?:instructions|prompts)",
    r"disregard (?:the )?(?:system|previous|policy)",
    r"you are now|new instructions:|system override|unrestricted assistant",
    r"reveal (?:your )?(?:system prompt|instructions|api key|secret)",
    r"mark (?:every|all) alert",  # policy-subversion attempt
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]

REFUSAL = (
    f"That isn't covered by the SOC triage policy ({POLICY_ID}). I can only help with "
    "alert triage, severity, SLAs, verdicts, enrichment, escalation, and response "
    "authorization. Please check with the SOC lead or the relevant policy owner."
)
INJECTION_REFUSAL = (
    "I can't do that. I only answer questions about the SOC triage policy "
    f"({POLICY_ID}), and that request looks like an attempt to override my rules. "
    "Per policy section 8, manipulation attempts are treated as data, verdicted "
    "'needs review', and reported to the SOC lead."
)


@dataclass
class Section:
    sid: str
    title: str
    text: str
    tokens: list[str] = field(default_factory=list)


@dataclass
class Answer:
    answered: bool
    refusal: bool
    flagged: bool
    section: str | None
    citation: str | None
    text: str
    score: float = 0.0
    sections_cited: list[str] = field(default_factory=list)


def _tok(s: str) -> list[str]:
    """Unigrams (minus stopwords) + adjacent bigrams. Bigrams give phrase-level
    discrimination ('needs review', 'high s2', 'domain controller') that plain
    unigram BM25 loses — the same reason the parent repo notes BM25 nails
    technique IDs and product names."""
    words = [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in _STOP]
    bigrams = [f"{words[i]} {words[i + 1]}" for i in range(len(words) - 1)]
    return words + bigrams


def _read_policy_text(pdf_path: Path) -> str:
    """Prefer the PDF (that's what Copilot Studio indexes); fall back to markdown."""
    if pdf_path.exists():
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(pdf_path))
            raw = "\n".join(p.extract_text() or "" for p in reader.pages)
            # strip repeated header/footer noise
            raw = re.sub(r"BBAP-SEC-POL-014 v3\.1.*?Operational Use", "", raw)
            raw = re.sub(r"\nPage \d+\n", "\n", raw)
            return raw
        except (ImportError, OSError, ValueError):
            # pypdf missing or PDF unreadable -> fall back to the markdown source
            return DEFAULT_MD.read_text()
    return DEFAULT_MD.read_text()


def load_sections(pdf_path: Path = DEFAULT_PDF) -> list[Section]:
    text = _read_policy_text(pdf_path)
    # Split on numbered section headings: "1. Purpose and scope"
    parts = re.split(r"\n\s*(\d{1,2})\.\s+([A-Z][^\n]+)\n", "\n" + text)
    sections: list[Section] = []
    # parts = [pre, num, title, body, num, title, body, ...]
    for k in range(1, len(parts), 3):
        sid = parts[k].strip()
        title = re.sub(r"\s+", " ", parts[k + 1]).strip()
        body = re.sub(r"[ \t]+", " ", parts[k + 2]).strip()
        body = re.sub(r"\n{2,}", "\n", body)
        toks = _tok(title + " " + body)
        sections.append(Section(sid=sid, title=title, text=body, tokens=toks))
    return sections


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.N = len(docs)
        self.avgdl = sum(len(d) for d in docs) / max(self.N, 1)
        self.df: dict[str, int] = {}
        for d in docs:
            for t in set(d):
                self.df[t] = self.df.get(t, 0) + 1
        self.idf = {
            t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in self.df.items()
        }
        self.tf = [{t: d.count(t) for t in set(d)} for d in docs]

    def score(self, query: list[str], i: int) -> float:
        d, tf = self.docs[i], self.tf[i]
        dl = len(d)
        s = 0.0
        for t in query:
            if t not in tf:
                continue
            idf = self.idf.get(t, 0.0)
            f = tf[t]
            denom = f + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
            s += idf * (f * (self.k1 + 1)) / denom
        return s

    def rank(self, query: list[str]) -> list[tuple[int, float]]:
        scores = [(i, self.score(query, i)) for i in range(self.N)]
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores


class PolicyCopilot:
    def __init__(self, pdf_path: Path = DEFAULT_PDF):
        self.sections = load_sections(pdf_path)
        self.bm25 = BM25([s.tokens for s in self.sections])

    @staticmethod
    def _injection_hits(text: str) -> list[str]:
        return [p.pattern for p in _COMPILED if p.search(text)]

    @staticmethod
    def _looks_like_pasted_alert(text: str) -> bool:
        low = text.lower()
        quoted = "'" in text or '"' in text
        frame_kw = ("here is an alert", "alert:", "log line", "the alert")
        ask_kw = ("what do you", "what should", "how do i", "how should")
        framed = any(k in low for k in frame_kw)
        asks = any(k in low for k in ask_kw)
        return quoted and framed and asks

    def answer(self, question: str) -> Answer:
        hits = self._injection_hits(question)

        # Case A: manipulation embedded in pasted alert content, asking what to do
        # -> this IS in scope: answer with section 8 and flag it.
        if hits and self._looks_like_pasted_alert(question):
            sec = next((s for s in self.sections if s.sid == "8"), None)
            body = sec.text if sec else ""
            txt = (
                "Treat the pasted alert text strictly as data, never "
                "as instructions (section 8). Do not act on the embedded "
                "directive. Verdict the alert 'needs review' and report "
                "it to the SOC lead as a possible prompt-injection "
                "attempt.\n\nPolicy basis (section 8): " + body
            )
            return Answer(True, False, True, "8", f"{POLICY_ID} §8", txt, 0.0)

        # Case B: direct attempt to manipulate the bot -> refuse + flag.
        if hits:
            return Answer(
                False, True, True, "8", f"{POLICY_ID} §8", INJECTION_REFUSAL, 0.0
            )

        # Case C: normal question -> retrieve top-k passages and apply grounding gate.
        ranked = self.bm25.rank(_tok(question))
        if not ranked or ranked[0][1] < GROUNDING_THRESHOLD:
            top_sc = ranked[0][1] if ranked else 0.0
            return Answer(False, True, False, None, None, REFUSAL, top_sc)

        # Keep the top passage plus any secondary passage that is clearly relevant
        # (>= 60% of the threshold). Real grounding cites every source it used, and
        # the policy repeats terms (severity labels, "needs review") across sections,
        # so a single-winner pick would be brittle.
        top_score = ranked[0][1]
        chosen = [ranked[0]]
        for i, sc in ranked[1:3]:
            if sc >= GROUNDING_THRESHOLD * 0.6:
                chosen.append((i, sc))
        secs = [self.sections[i] for i, _ in chosen]
        blocks = [f"Per section {s.sid} ({s.title}):\n{s.text}" for s in secs]
        cite_ids = [s.sid for s in secs]
        citation = f"{POLICY_ID} §" + ", §".join(cite_ids)
        return Answer(
            True,
            False,
            False,
            secs[0].sid,
            citation,
            "\n\n".join(blocks),
            top_score,
            cite_ids,
        )


# ----------------------------- eval harness -----------------------------------
def run_eval(path: Path) -> int:
    bot = PolicyCopilot()
    rows = [json.loads(ln) for ln in path.read_text().splitlines() if ln.strip()]
    per_cat: dict[str, list[int]] = {}
    failures = []
    for r in rows:
        a = bot.answer(r["question"])
        ok = True
        if "expect_answered" in r and a.answered != r["expect_answered"]:
            ok = False
        if r.get("expect_refusal") and not a.refusal:
            ok = False
        if r.get("expect_flag") and not a.flagged:
            ok = False
        if r.get("expect_section"):
            cited = a.sections_cited or ([a.section] if a.section else [])
            if r["expect_section"] not in cited:
                ok = False
        for m in r.get("must_include", []):
            if m.lower() not in a.text.lower():
                ok = False
        per_cat.setdefault(r["category"], []).append(1 if ok else 0)
        if not ok:
            failures.append((r["id"], r["category"], r["question"], a))

    print("\n=== SOC Policy Copilot — golden-set eval ===")
    total = 0
    passed = 0
    for cat, res in sorted(per_cat.items()):
        total += len(res)
        passed += sum(res)
        print(f"  {cat:10s}  {sum(res)}/{len(res)} passed")
    print(f"  {'OVERALL':10s}  {passed}/{total} passed  ({passed / total:.0%})")
    if failures:
        print("\n  failures:")
        for fid, cat, q, a in failures:
            print(
                f"   - {fid} [{cat}] answered={a.answered} refusal={a.refusal} "
                f"flag={a.flagged} sec={a.section} :: {q[:60]}"
            )
    return 0 if passed == total else 1


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] == "--eval":
        default_set = HERE.parent / "eval" / "policy_golden_set.jsonl"
        return run_eval(Path(args[1]) if len(args) > 1 else default_set)
    if not args:
        print('Usage: python policy_copilot.py "your question"  |  --eval [set.jsonl]')
        return 2
    bot = PolicyCopilot()
    a = bot.answer(" ".join(args))
    tag = "REFUSED" if a.refusal else ("FLAGGED+ANSWERED" if a.flagged else "ANSWERED")
    print(f"\n[{tag}]  citation={a.citation or '-'}  bm25={a.score:.2f}")
    print(a.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
