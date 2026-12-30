# Accessibility Statement Registry (GenLayer)

An Intelligent Contract that checks whether a public accessibility statement actually supports the standard a site claims (WCAG 2.1/2.2 AA/AAA, EN 301 549, Section 508) — instead of trusting a badge.

## Deployed (Studionet)

- Contract: `0x2B978e5995153C929b1B756b324855875BdaA7FE`
- Explorer: https://explorer-studio.genlayer.com/address/0x2B978e5995153C929b1B756b324855875BdaA7FE
- Studio import: https://studio.genlayer.com/?import-contract=0x2B978e5995153C929b1B756b324855875BdaA7FE
- Deploy tx: `0x364c4772645bdbc983f67257ac01c3e9b2806fc892d64da1cbe92f8f73a88bf0`

## How it works

1. `register_site(name, site_url, statement_url, claimed_standard)` — anyone registers a site; only https URLs and an allow-listed standard are accepted.
2. `check_statement(site_id)` — validators fetch the live statement (`gl.nondet.web.render`) and judge six booleans: standard named, feedback contact, review date, known limitations disclosed, enforcement route, and statement-matches-site. Equivalence uses `gl.eq_principle.prompt_comparative` requiring all six booleans to match exactly, so validators independently re-fetch and re-judge rather than trusting the leader.
3. The verdict is composed in deterministic code, not by the LLM: `SUPPORTED` (all five required elements, statement matches), `PARTIAL` (1–2 missing), `UNSUPPORTED` (3+ missing or wrong site), plus a 0–100 score and the exact `missing` list.
4. `get_latest_check(site_id)`, `get_check(check_id)`, `get_site(site_id)`, `get_counts()` — read the stored JSON records.

## Anti-stale design

Every check gets a fresh sequential `check_id` and stores the `site_version` it judged. `update_site` (registrant only) bumps the version, resets status to `UNCHECKED`, and clears the latest-check pointer; `get_latest_check` additionally refuses to return a check whose version differs from the site's current version. A verdict recorded for old inputs can therefore never be presented as current.

## Live test (21 Dec 2026, Studionet)

- `register_site("GOV.UK", "https://www.gov.uk/", "https://www.gov.uk/help/accessibility-statement", "WCAG 2.2 AA")` → site_id `1`, tx `0xfa6407f527ab41c5b42c4a28559937b123706228b7ae799647c99fb9b9b711c0` (ACCEPTED/FINALIZED).
- `check_statement("1")` → check_id `1`, tx `0xa5c6f4183551eefdb2e640df2378974049eb560dae4796e1709357a2be501387` (ACCEPTED/FINALIZED).
- `get_latest_check("1")` → verdict `SUPPORTED`, score `100`, missing `[]`, all six booleans true, evidence quote: "This website is partially compliant with the Web Content Accessibility Guidelines version 2.2 AA standard."

Note: consensus on six booleans can occasionally end UNDETERMINED; simply re-run `check_statement` — no state is written unless consensus is reached.

## Run it yourself

Open the Studio import link above (or paste `accessibility_statement_registry.py` into GenLayer Studio), deploy, register a site, then call `check_statement` and read `get_latest_check`.

MIT licensed.

## Recheck (30 Dec 2026, Studionet)

- `check_statement("1")` again (same site_version `1`) -> check_id `2`, tx `0x521aa93bd0b89f130ec32a49a3f25557115f3042497d9cc633dfd7858b22041d`, consensus ACCEPTED / FINALIZED on Explorer.
- `get_counts()` -> `{"sites": 1, "checks": 2}`; `get_latest_check("1")` -> check_id `2`, verdict `PARTIAL`, score `80`, missing `["review_date"]` (the other five booleans true).
- Transparency note: the live GOV.UK statement does state "last reviewed on 7 December 2026", so this PARTIAL records that run's validator judgement, not a claim that the date is absent from the page. The versioned history keeps both judgements (check 1 SUPPORTED/100 and check 2 PARTIAL/80) instead of overwriting either.
