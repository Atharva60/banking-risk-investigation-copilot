"""Evidence packets, typed drafts, citation validation, and safe rendering."""
import json
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


def fixture_packet(row):
    """Build a labelled offline packet for reproducible baseline evaluation."""
    from app.config import ROOT
    data = {"case": {k: row[k] for k in ("case_id", "merchant_id", "amount_minor", "currency", "reason", "status")},
            **{k: row[k] for k in ("transaction", "order", "refund", "delivery", "communications")}}
    return {"evidence": {kind: {"data": value, "source_id": f"{kind}:{row['case_id']}", "source": "synthetic fixture"}
                          for kind, value in data.items()},
            "policies": json.loads((ROOT / "data/policies.json").read_text()), "transport": "fixture"}


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    statement: str = Field(min_length=1, max_length=1500)
    source_ids: list[str] = Field(min_length=1, max_length=10)


class TimelineEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    happened_at: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=1000)
    source_ids: list[str] = Field(min_length=1, max_length=10)


class InvestigationDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    case_id: str
    merchant_id: str
    summary: str = Field(min_length=1, max_length=3000)
    recommendation: Literal["DO_NOT_CONTEST", "GATHER_MORE_EVIDENCE", "CONSIDER_REPRESENTMENT"]
    findings: list[Finding] = Field(min_length=1, max_length=20)
    chronology: list[TimelineEvent] = Field(default_factory=list, max_length=50)
    missing_evidence: list[str] = Field(max_length=20)
    contradictions: list[str] = Field(max_length=20)
    analyst_checks: list[str] = Field(min_length=1, max_length=20)


def guard_recommendation(packet):
    refund = packet["evidence"]["refund"]["data"]
    amount = packet["evidence"]["case"]["data"]["amount_minor"]
    if refund.get("status") == "COMPLETED" and refund.get("amount_minor", 0) >= amount:
        return "DO_NOT_CONTEST"
    # Our current packet lacks inspected signature/recipient evidence. A model
    # cannot promote these fictional cases into an eligibility determination.
    return "GATHER_MORE_EVIDENCE"


def deterministic_draft(packet):
    """Explicit evidence-only baseline for tests/evaluation; not LLM generation."""
    case = packet["evidence"]["case"]["data"]
    delivery = packet["evidence"]["delivery"]["data"]
    order = packet["evidence"]["order"]["data"]
    mismatch = delivery.get("address") and delivery.get("address") != order.get("agreed_delivery_address")
    return InvestigationDraft(case_id=case["case_id"], merchant_id=case["merchant_id"],
        summary=f"Synthetic {case['reason']} dispute for {case['amount_minor']} minor units {case['currency']}.",
        recommendation=guard_recommendation(packet),
        findings=[Finding(statement="The case and delivery record were retrieved; delivery alone does not establish receipt by the authorized recipient.",
                          source_ids=[f"case:{case['case_id']}", f"delivery:{case['case_id']}", "DEMO-POL-001@1.0"])],
        missing_evidence=["Inspected signature and authorized-recipient verification", "Verified scheme rule version and deadline"],
        contradictions=["Delivery address differs from the agreed order address."] if mismatch else [],
        analyst_checks=["Review refunds and customer communications.", "Verify actual delivery evidence and applicable rules before any action."])


def validate_draft(draft, packet):
    case = packet["evidence"]["case"]["data"]
    if draft.case_id != case["case_id"] or draft.merchant_id != case["merchant_id"]:
        raise ValueError("Generated draft changed the authorized case identity.")
    allowed = {v["source_id"] for v in packet["evidence"].values()}
    allowed |= {f"{p['id']}@{p['version']}" for p in packet["policies"]}
    for finding in [*draft.findings, *draft.chronology]:
        if not set(finding.source_ids) <= allowed:
            raise ValueError("Draft contains invented source references.")
    if draft.recommendation != guard_recommendation(packet):
        raise ValueError("Draft recommendation violates deterministic evidence safeguards.")
    return draft


def report_envelope(draft, packet, provider, usage=None):
    validate_draft(draft, packet)
    return json.dumps({"format": "investigation-draft-v1", "draft": draft.model_dump(),
                       "packet": packet, "generation": {"provider": provider, "usage": usage or {}}}, ensure_ascii=True, default=str)


def markdown_report(envelope):
    draft = InvestigationDraft.model_validate(envelope["draft"])
    lines = [f"## Preliminary representment draft: {draft.case_id}",
             f"Merchant: {draft.merchant_id}", "Fictional demonstration policies; not scheme or legal guidance.",
             f"Recommendation for review: {draft.recommendation}", "", "### Case summary", draft.summary, "", "### Findings"]
    for finding in draft.findings:
        lines.append(f"- {finding.statement} [Sources: {', '.join(finding.source_ids)}]")
    lines += ["", "### Transaction chronology"]
    if not draft.chronology:
        lines.append("No timestamped chronology was supplied in this draft; verify the underlying evidence.")
    for event in draft.chronology:
        lines.append(f"- {event.happened_at}: {event.description} [Sources: {', '.join(event.source_ids)}]")
    for title, items in [("Missing evidence", draft.missing_evidence), ("Contradictions", draft.contradictions),
                         ("Analyst checks", draft.analyst_checks)]:
        lines += ["", f"### {title}"] + [f"- {item}" for item in items]
    lines += ["", "### Policy citations"]
    for policy in envelope["packet"]["policies"]:
        lines.append(f"- {policy['id']}@{policy['version']} / {policy['section']}: {policy['text']}")
    lines += ["", "### Evidence references"]
    for evidence in envelope["packet"]["evidence"].values():
        lines.append(f"- {evidence['source_id']}: {evidence['source']}")
    return "\n".join(lines)
