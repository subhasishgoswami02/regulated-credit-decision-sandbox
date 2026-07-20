# Regulated Credit Decision Sandbox

Policy-as-code for a lending decision, with the parts regulators actually ask
about: adverse-action reason codes, a reproducible audit trail, and a human
review path for borderline cases. Everything here is synthetic. The thresholds,
applicants, and reason-code text are illustrative and do not represent any
lender's real underwriting.

I build decisioning products in regulated lending. Most of that work cannot be
open-sourced. This is a small, honest analog of the design, so the ideas can be
inspected without any confidential data attached.

## The idea

A decision engine is easy to write and hard to govern. The hard part is not
"approve or decline." It is being able to answer, months later, why a specific
applicant got a specific answer, under which version of the policy, and whether
a person or a rule made the call.

Three design choices carry that weight.

**Policy is data, not code.** Every threshold lives in versioned YAML under
`policy/`. Raising the minimum score or adding a served country is a reviewable
diff, not a code change. The engine is just the interpreter.

**Declines carry reasons, approvals carry prices.** A decline returns
adverse-action reason codes styled after the ECOA / Regulation B requirement to
disclose the principal reasons, capped at four the way a real notice would be.
An approval returns a risk-based price from the tier the applicant qualifies for.

**Borderline does not mean declined.** A thin-file applicant with no score, a
score in the gray band, or a debt-to-income ratio near the limit routes to a
human review queue instead of being auto-declined. The machine handles the clear
cases and escalates the judgment calls.

Every decision is written once to an append-only audit log with the policy
version that produced it, so any past decision can be explained and reproduced.

## Layout

```
engine.py       the deterministic decision function
audit.py        append-only JSON Lines audit log
cli.py          run the sample or a single applicant
policy/         eligibility, pricing, and adverse-action codes (the policy)
data/           synthetic sample applications
tests/          unit tests for each rule and route
```

## Run it

```bash
pip install -r requirements.txt
python cli.py batch          # decide every synthetic applicant
python cli.py policy-version # print the current policy hash
pytest -q                    # run the tests
```

Decide a single applicant:

```bash
python cli.py decide '{"applicant_ref":"X1","age":26,"country":"US","visa_status":"F-1","program":"masters","requested_amount":40000,"income_verified":true,"credit_score":655,"dti":0.3}'
```

That one lands in review, because 655 sits in the gray band. Drop the score to
600 and it declines with reason code AA01.

## What this demonstrates

- Separation of policy from engine, so non-engineers can read and change the rules
- Adverse-action reason codes tied to the rules that fired, not bolted on after
- A review path as a first-class outcome, not an afterthought
- An audit trail keyed to a policy version, so decisions are reproducible
- Determinism and tests around every rule, so a policy change has a visible blast radius

## What this is not

It is not a model, a real policy, or production code. There is no personal or
employer data anywhere in it. The scoring is a set of hand-written thresholds
chosen to show the decision shapes, not to price real risk.

---

Built by Subhasish Goswami. Code written with AI assistance, inside the design
and the tests defined here.
