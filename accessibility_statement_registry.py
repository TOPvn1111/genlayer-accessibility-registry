# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
import genlayer as gl
from genlayer.types import *
import json

ALLOWED_STANDARDS = ["WCAG 2.1 AA", "WCAG 2.2 AA", "WCAG 2.1 AAA", "WCAG 2.2 AAA", "EN 301 549", "Section 508"]
REQUIRED_FIELDS = ["standard_named", "feedback_contact", "review_date", "known_limitations", "enforcement_route"]


def _require_https(url: str, label: str) -> None:
    if not url.startswith("https://") or len(url) > 500 or " " in url:
        raise Exception(label + " must be a valid https URL")


def _parse_result(raw: str) -> dict:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise Exception("result must be a JSON object")
    for field in REQUIRED_FIELDS + ["statement_matches_site"]:
        if not isinstance(data.get(field), bool):
            raise Exception("missing boolean field: " + field)
    return data


class AccessibilityStatementRegistry(gl.contract.Contract):
    """Checks whether a public accessibility statement supports the
    standard a site claims. Validators independently re-fetch and
    re-judge the live statement; the verdict is composed in deterministic
    code. Every check gets a fresh sequential ID, and updating a site
    bumps its version and clears the latest-check pointer, so a stale
    verdict can never be presented as current for changed inputs.
    """

    sites: gl.storage.TreeMap[str, str]
    checks: gl.storage.TreeMap[str, str]
    latest_check_by_site: gl.storage.TreeMap[str, str]
    site_count: u256
    check_count: u256

    def __init__(self):
        self.site_count = u256(0)
        self.check_count = u256(0)

    @gl.public.write
    def register_site(self, name: str, site_url: str, statement_url: str, claimed_standard: str) -> str:
        if len(name.strip()) < 2 or len(name) > 120:
            raise Exception("name must be 2-120 characters")
        _require_https(site_url, "site_url")
        _require_https(statement_url, "statement_url")
        if claimed_standard not in ALLOWED_STANDARDS:
            raise Exception("claimed_standard must be one of: " + ", ".join(ALLOWED_STANDARDS))
        self.site_count = u256(int(self.site_count) + 1)
        site_id = str(int(self.site_count))
        record = {"site_id": site_id, "name": name.strip(), "site_url": site_url, "statement_url": statement_url, "claimed_standard": claimed_standard, "registrant": gl.message.sender_address.as_hex, "version": 1, "status": "UNCHECKED"}
        self.sites[site_id] = json.dumps(record)
        self.latest_check_by_site[site_id] = ""
        return site_id

    @gl.public.write
    def update_site(self, site_id: str, site_url: str, statement_url: str, claimed_standard: str) -> str:
        raw = self.sites.get(site_id, "")
        if raw == "":
            raise Exception("unknown site_id")
        record = json.loads(raw)
        if record["registrant"] != gl.message.sender_address.as_hex:
            raise Exception("only the registrant can update this site")
        _require_https(site_url, "site_url")
        _require_https(statement_url, "statement_url")
        if claimed_standard not in ALLOWED_STANDARDS:
            raise Exception("claimed_standard must be one of: " + ", ".join(ALLOWED_STANDARDS))
        record["site_url"] = site_url
        record["statement_url"] = statement_url
        record["claimed_standard"] = claimed_standard
        record["version"] = int(record["version"]) + 1
        record["status"] = "UNCHECKED"
        self.sites[site_id] = json.dumps(record)
        self.latest_check_by_site[site_id] = ""
        return site_id

    @gl.public.write
    def check_statement(self, site_id: str) -> str:
        raw = self.sites.get(site_id, "")
        if raw == "":
            raise Exception("unknown site_id")
        site = json.loads(raw)
        name = site["name"]
        site_url = site["site_url"]
        statement_url = site["statement_url"]
        claimed = site["claimed_standard"]

        def leader() -> str:
            page = gl.nondet.web.render(statement_url, mode="text")
            prompt = ("You are auditing a public accessibility statement. Judge only from the fetched page text below; if an element is not clearly present, answer false for it.\n\n" "Site name: " + name + "\n" "Site URL: " + site_url + "\n" "Statement URL: " + statement_url + "\n" "Claimed standard: " + claimed + "\n\n" "Fetched statement text (may be truncated):\n" + page[:8000] + "\n\n" "Answer these exact questions:\n" "- standard_named: does the statement name the claimed standard or an equivalent conformance level?\n" "- feedback_contact: is there a concrete way to report an accessibility problem (email, form, phone or contact link)?\n" "- review_date: does it give a preparation, review or update date?\n" "- known_limitations: does it disclose known non-accessible content or limitations, or explicitly state full compliance?\n" "- enforcement_route: does it explain what to do if the response is unsatisfactory (complaint or enforcement body)?\n" "- statement_matches_site: is this statement clearly about the named site, not a different organisation or service?\n\n" "Return ONLY valid JSON with this exact shape, no markdown:\n" '{"standard_named": true, "feedback_contact": true, "review_date": true, "known_limitations": true, "enforcement_route": true, "statement_matches_site": true, "evidence_quote": "short verbatim quote", "reason": "one sentence"}')
            return gl.nondet.exec_prompt(prompt)

        def validator(leader_result) -> bool:
            if not isinstance(leader_result, gl.vm.Return):
                return False
            try:
                leader_data = _parse_result(leader_result.calldata)
                own_data = _parse_result(leader())
            except Exception:
                return False
            for field in REQUIRED_FIELDS + ["statement_matches_site"]:
                if leader_data[field] != own_data[field]:
                    return False
            return True

        result_raw = gl.vm.run_nondet_unsafe(leader, validator)
        data = _parse_result(result_raw)
        missing = [f for f in REQUIRED_FIELDS if not data[f]]
        if not data["statement_matches_site"]:
            verdict = "UNSUPPORTED"
        elif len(missing) == 0:
            verdict = "SUPPORTED"
        elif len(missing) <= 2:
            verdict = "PARTIAL"
        else:
            verdict = "UNSUPPORTED"
        present = len(REQUIRED_FIELDS) - len(missing)
        score = int(present * 100 / len(REQUIRED_FIELDS))
        self.check_count = u256(int(self.check_count) + 1)
        check_id = str(int(self.check_count))
        check = {"check_id": check_id, "site_id": site_id, "site_version": int(site["version"]), "claimed_standard": claimed, "statement_url": statement_url, "verdict": verdict, "score": score, "missing": missing, "standard_named": data["standard_named"], "feedback_contact": data["feedback_contact"], "review_date": data["review_date"], "known_limitations": data["known_limitations"], "enforcement_route": data["enforcement_route"], "statement_matches_site": data["statement_matches_site"], "evidence_quote": str(data.get("evidence_quote", ""))[:240], "reason": str(data.get("reason", ""))[:300], "checker": gl.message.sender_address.as_hex}
        self.checks[check_id] = json.dumps(check)
        self.latest_check_by_site[site_id] = check_id
        site["status"] = verdict
        self.sites[site_id] = json.dumps(site)
        return check_id

    @gl.public.view
    def get_site(self, site_id: str) -> str:
        return self.sites.get(site_id, "")

    @gl.public.view
    def get_check(self, check_id: str) -> str:
        return self.checks.get(check_id, "")

    @gl.public.view
    def get_latest_check(self, site_id: str) -> str:
        check_id = self.latest_check_by_site.get(site_id, "")
        if check_id == "":
            return ""
        raw_check = self.checks.get(check_id, "")
        raw_site = self.sites.get(site_id, "")
        if raw_check == "" or raw_site == "":
            return ""
        if int(json.loads(raw_check)["site_version"]) != int(json.loads(raw_site)["version"]):
            return ""
        return raw_check

    @gl.public.view
    def get_counts(self) -> str:
        return json.dumps({"sites": int(self.site_count), "checks": int(self.check_count)})
