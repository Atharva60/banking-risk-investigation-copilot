"""Reproducible evidence-only evaluation; never invokes an LLM."""
import json
import time
from app.config import ROOT
from app.reporting import deterministic_draft, validate_draft, report_envelope, markdown_report, fixture_packet
from app.services.pdf_report import render_pdf


def main():
    results=[]
    output=ROOT/"output/evaluation"; output.mkdir(parents=True,exist_ok=True)
    for row in json.loads((ROOT/"data/scenarios.json").read_text()):
        start=time.monotonic(); packet=fixture_packet(row)
        draft=validate_draft(deterministic_draft(packet),packet)
        envelope=json.loads(report_envelope(draft,packet,"stub",{"model_calls":0}))
        results.append({"case_id":row["case_id"],"recommendation":draft.recommendation,
                        "expected":row["expected_recommendation"],"passed":draft.recommendation==row["expected_recommendation"],
                        "elapsed_seconds":round(time.monotonic()-start,4),"model_calls":0})
        (output/f"{row['case_id']}.json").write_text(json.dumps(envelope,indent=2))
        (output/f"{row['case_id']}.pdf").write_bytes(render_pdf(markdown_report(envelope)))
    (output/"results.json").write_text(json.dumps({"mode":"deterministic-baseline-not-LLM-quality",
        "results":results},indent=2))
    print(f"Baseline: {sum(r['passed'] for r in results)}/{len(results)} scenarios passed; zero model calls.")


if __name__ == "__main__": main()
