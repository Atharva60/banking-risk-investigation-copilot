"""Versioned fictional local policies or Bedrock Knowledge Base retrieval."""
import json
from app.config import ROOT, setting


def retrieve_policies(case_id):
    if setting("POLICY_BACKEND", "local") == "local":
        return json.loads((ROOT / "data/policies.json").read_text())
    import boto3
    from botocore.config import Config
    client = boto3.client("bedrock-agent-runtime", region_name=setting("BEDROCK_REGION", "us-east-1"),
                          config=Config(ignore_configured_endpoint_urls=True))
    response = client.retrieve(knowledgeBaseId=setting("KNOWLEDGE_BASE_ID"),
        retrievalQuery={"text": "goods not received chargeback evidence refunds analyst review"},
        retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": 5}})
    results = []
    for item in response.get("retrievalResults", []):
        metadata = item.get("metadata", {})
        # Missing provenance is rejected, not silently turned into authoritative rules.
        if not metadata.get("policy_id") or not metadata.get("version"):
            continue
        results.append({"id": metadata["policy_id"], "version": metadata["version"],
                        "fictional": metadata.get("fictional", True),
                        "section": metadata.get("section", "Retrieved passage"),
                        "text": item["content"].get("text", ""), "location": item.get("location", {})})
    if not results:
        raise ValueError("No policy passages with verifiable IDs and versions were retrieved.")
    return results
