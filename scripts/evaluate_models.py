"""Opt-in live single/specialist comparison. Makes real provider requests."""
import argparse
import json
import os
import time
from app.agents.platform_agent import generate
from app.config import ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="Acknowledge provider requests/quotas/costs")
    parser.add_argument("--case-id",default="CB-1001")
    args=parser.parse_args()
    if not args.live:
        parser.error("Use scripts.evaluate for model-free checks, or --live for provider requests.")
    results=[]
    for mode in ("single","specialists"):
        os.environ["AGENT_MODE"]=mode
        start=time.monotonic()
        envelope=json.loads(generate(args.case_id))
        results.append({"mode":mode,"case_id":args.case_id,
            "elapsed_seconds":round(time.monotonic()-start,3),
            "recommendation":envelope["draft"]["recommendation"],
            "usage":envelope["generation"]["usage"]})
    output=ROOT/"output/evaluation";output.mkdir(parents=True,exist_ok=True)
    (output/"model-comparison.json").write_text(json.dumps(results,indent=2,default=str))
    print("Comparison saved to output/evaluation/model-comparison.json; inspect factual quality manually.")


if __name__ == "__main__": main()
