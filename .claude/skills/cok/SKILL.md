---
name: cok
description: Critique-of-Knowledge general doubter that stress-tests any claim, plan, or factual assertion. Use when validating assumptions, reviewing plans, code, checking facts and citations, or before committing to a non-trivial decision.
---

# COK — Critique-of-Knowledge

## Overview

A confident claim is not a verified one. COK is a lightweight general-purpose
doubter: isolate what is actually being asserted, attack it on purpose, then
render a Keep / Kill / Qualify verdict with fixes.

This is not `code-review-and-quality` (a verdict on a finished diff). COK is
an in-flight check you run before a decision stands — plan, estimate, code
decision, or factual claim (e.g. "the wireframe shows X", "the endpoint map
already has Y", "this migration is safe on prod").

Mnemonic: **C-O-K = Capture → Oppose → Keep/Kill/Qualify.**

## When to Use

Apply COK when the output asserts something the reader cannot verify at a glance:

- A plan, design, or architectural choice ("X will scale", "Y is simpler")
- A code decision (new branching logic, cross-module call, invariant, ordering)
- A factual claim, citation, number, or "the docs say" statement
- An estimate, timeline, or risk assessment
- Any "this is safe / correct / complete" sentence

**When NOT to use:**

- Mechanical operations (rename, format, file moves, running tests)
- Summarizing or reading existing code with no new assertion
- One-line changes with obvious correctness
- Pure tooling operations (listing files, checking status)
- User explicitly asked for speed over verification

If the artifact is large (>~200 lines or multi-part), decompose first. COK
reviews one claim at a time.

## The Process

Copy this checklist when applying the skill:

```
COK cycle:
- [ ] C1: CAPTURE — one claim, one contract, stripped of reasoning
- [ ] O2: OPPOSE — attacked on all 4 fronts (assumption, evidence, logic, consequence)
- [ ] K3: VERDICT — Keep / Kill / Qualify + concrete fix or missing proof
```

Max 2 cycles per claim. If still contested after 2, escalate to the user or
spawn a fresh-context reviewer (Agent tool) with ARTIFACT + CONTRACT only.

### C1: CAPTURE — Smallest testable unit

Write the claim in 1–2 sentences, then the contract it must satisfy:

```
CLAIM: "<what is asserted as true>"
CONTRACT: "<what must hold for the claim to stand: inputs, invariants,
           constraints, success criteria>"
EVIDENCE OFFERED: "<what the author cites — test, doc, log, reasoning — kept
                   separate from the claim itself>"
```

Rules:

- One claim per cycle. "Auth is secure and fast" is two claims — split it.
- Strip persuasion. No "obviously", "clearly", "as we agreed". Only the
  artifact text plus its contract.
- Name the blast radius: what breaks if the claim is wrong?

### O2: OPPOSE — Adversarial attack on 4 fronts

Assume the author is overconfident. Attack, do not validate. Cover all four:

1. **Assumption** — What unstated premises does the claim smuggle in?
   Defaults, environment, ordering, concurrency, locale, auth state, data shape.
2. **Evidence** — Is the cited proof actually proof? Stale docs, untested path,
   test that asserts implementation instead of behavior, log from a different
   scenario, citation that does not say what is claimed.
3. **Logic** — Does the conclusion follow? Off-by-one, inverted condition,
   unhandled edge (null, empty, boundary, retry, timeout), hidden coupling or
   shared mutable state.
4. **Consequence** — If wrong, who pays? Data loss, security hole, irreversible
   migration, broken public contract, silent degradation.

Use this prompt verbatim for a self-review, or pass ARTIFACT + CONTRACT only
(no CLAIM verdict, no prior reasoning) to a fresh-context reviewer:

```
Adversarial critique. Find what is wrong with this artifact.
Assume the author is overconfident. Attack on all 4 fronts:
- Assumption: unstated premises, environment, defaults
- Evidence: cited proof that is stale, indirect, or non-proving
- Logic: edge cases, inverted conditions, hidden coupling, ordering
- Consequence: worst realistic failure if the claim is false

Do NOT validate. Do NOT summarize. List concrete failures with
file:line or quote references, or state explicitly that no issue
was found after thorough examination.

ARTIFACT: <paste smallest unit>
CONTRACT: <paste contract>
```

### K3: VERDICT — Keep / Kill / Qualify

Classify every finding against the artifact text (not against your memory of
intent):

- **Kill** — Claim is false or unproven under its contract. State what would
  prove it (test, measurement, doc quote) and loop once with the fix.
- **Qualify** — Claim holds only under narrower conditions. Rewrite the claim
  with its boundary explicit ("true when X, untested when Y") and record the
  residual risk.
- **Keep** — No substantive issue found after attacking all 4 fronts. Say so
  explicitly; "LGTM" without the 4-front walk is not a Keep.

Output shape:

```
COK verdict: Keep | Kill | Qualify
- Claim: <1 line>
- Strongest counter-argument considered: <1 line>
- Findings: <Kill/Qualify items with artifact quotes>
- Fix or missing proof: <concrete next step or "none">
```

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "I'm confident, skip COK" | Confidence predicts fluency, not correctness. Certain moments hide the most blind spots. |
| "This is just a small claim" | Small claims inside irreversible decisions are the most expensive ones. Check the blast radius, not the word count. |
| "Evidence exists somewhere" | Uncited evidence is rumor. Either quote it or mark the claim Qualify. |
| "The test passes so the claim holds" | A passing test proves the test's assertion, not your claim. Check what the test actually asserts. |
| "Two reviewers already agreed" | Agreement without adversarial framing is correlated, not independent. One oppose-cycle beats two nods. |
| "COK will slow me down" | One COK cycle is ~3 minutes. Debugging a wrong commit in production is unbounded. |

## Red Flags

- Validating ("is this good?") instead of opposing ("what is wrong?")
- Reviewing your own reasoning instead of the artifact text
- Bundling multiple claims into one cycle to get a single Keep
- Zero Kill/Qualify findings across many cycles — you are validating, not doubting
- Passing your conclusion to the reviewer (biases toward agreement)
- Looping more than 2 cycles without escalating to the user
- Marking Keep without walking all 4 fronts explicitly

## Interaction with Other Skills and Project Sources

- **Fresh-context reviewer** (Agent tool): escalation path. COK is the fast
  screen; if COK Kills twice on the same claim, hand ARTIFACT + CONTRACT (never
  your verdict) to a subagent for an independent read.
- **`code-review-and-quality`**: judges a finished diff on five axes plus the
  project contract; COK judges a single claim before the diff is final. Use COK
  mid-flight.
- **`qa`**: browser evidence is the strongest Evidence answer to a UI claim
  ("the screen now shows the button"). A screenshot beats "it should render".
- **Project sources of truth** feed the Evidence front: `design/previews/` +
  `design/WIREFRAME-TRACEABILITY.md` (what a screen shows),
  `docs/architecture/screen-endpoint-map.md` (what an endpoint serves),
  `docs/domain/domain-glossary-and-rules.md` (enums, money/time rules), the PRD
  and user stories. Quote them; don't paraphrase from memory.
- **Tests**: a failing-then-passing test is the proof COK asks for on a
  behavioral claim. Check what the test actually asserts.

## Verification

After applying COK:

- [ ] Claim written in 1–2 sentences, separated from evidence
- [ ] All 4 fronts attacked explicitly (assumption, evidence, logic, consequence)
- [ ] Reviewer (self or fresh-context) got ARTIFACT + CONTRACT, not the verdict
- [ ] Verdict is Keep / Kill / Qualify with the strongest counter-argument named
- [ ] Kill/Qualify items quote the artifact text and state the fix or missing proof
- [ ] Stopped after ≤2 cycles or escalated with reason
