# Integrating the SOC Policy Copilot into `agentic-soc-triage`

This module is **purely additive**. You keep your existing architecture exactly as it
is and drop this in as **one new top-level subfolder**. No existing file needs to
change; the two glue snippets at the bottom are optional conveniences.

## Target layout (after integration)

```
agentic-soc-triage/
├── README.md                       # your existing file (optional 6-line pointer added)
├── Makefile                        # your existing file (optional target added)
├── src/soc_triage/…                # UNCHANGED
├── tests/…                         # UNCHANGED
├── data/ configs/ deployment/ docs/ …   # UNCHANGED
└── copilot-studio-policy-copilot/  # <-- NEW: this module, self-contained
    ├── README.md
    ├── docs/SOC_Policy_Copilot_MASTER.md
    ├── knowledge/ agent/ eval/ prototype/ tests/
    └── .gitignore
```

The module is self-contained and uses only **relative paths**, so it runs identically
whether it lives here or standalone. Its internal `../README.md` reference resolves to
*your* main README once nested — intentional, so the two agents cross-link.

## Step 1 — place the folder

From wherever you unzipped it (rename first if your unzip produced a different folder
name):

```bash
# if the unzipped folder isn't already named copilot-studio-policy-copilot:
mv "BBAP-Sec Agentic SOC" copilot-studio-policy-copilot

# move it into the main repo:
mv copilot-studio-policy-copilot /path/to/agentic-soc-triage/
```

## Step 2 — verify it runs from inside the repo

```bash
cd /path/to/agentic-soc-triage/copilot-studio-policy-copilot
pip install -r prototype/requirements.txt
python prototype/policy_copilot.py --eval eval/policy_golden_set.jsonl   # 15/15
pytest -q tests                                                          # 5 passed
```

## Step 3 — commit (same repo, new subtree)

```bash
cd /path/to/agentic-soc-triage
git add copilot-studio-policy-copilot
git commit -m "Add Copilot Studio low-code companion: SOC Policy Copilot (agent + offline twin + eval + docs)"
git push
```

---

## Optional glue (additive only — skip if you want it fully isolated)

### A. Pointer in the main `README.md`

Append this short section so a reader discovers the low-code companion. It adds; it
changes nothing.

```markdown
## Low-code companion — SOC Policy Copilot

Alongside this pro-code triage agent, [`copilot-studio-policy-copilot/`](copilot-studio-policy-copilot/)
is a **Microsoft Copilot Studio** agent that answers analyst questions from the SOC
policy PDF — grounded, with guardrails that refuse off-topic questions and resist
prompt injection. Same domain and security posture (privilege separation,
human-in-the-loop, injection as a first-class threat), delivered low-code. It ships
with an offline Python twin and a golden-set eval so the guardrails are tested, not
just claimed. See its [master document](copilot-studio-policy-copilot/docs/SOC_Policy_Copilot_MASTER.md).
```

### B. `Makefile` target

Append to your existing Makefile (uses a tab, like your other recipes):

```makefile
copilot-eval:  ## eval + guardrail tests for the Copilot Studio companion
	cd copilot-studio-policy-copilot && \
	pip install -r prototype/requirements.txt -q && \
	python prototype/policy_copilot.py --eval eval/policy_golden_set.jsonl && \
	pytest -q tests
```

### C. CI (optional separate job in `.github/workflows/ci.yml`)

Add as a **new job** so it never touches your existing pipeline:

```yaml
  copilot-module:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - name: Eval + tests for the Copilot Studio companion
        working-directory: copilot-studio-policy-copilot
        run: |
          pip install -r prototype/requirements.txt pytest
          python prototype/policy_copilot.py --eval eval/policy_golden_set.jsonl
          pytest -q tests
```

That's it. Your architecture stays intact; the new agent lives beside it and, together,
they tell the pro-code + low-code story end to end.
