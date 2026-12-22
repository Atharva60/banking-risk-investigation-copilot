"""Explicit AWS-only ingestion action after reviewing/provisioning the KB stack."""
import argparse
import boto3
from botocore.config import Config
from app.config import setting


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--knowledge-base-id",required=True)
    parser.add_argument("--data-source-id",required=True)
    args=parser.parse_args()
    client=boto3.client("bedrock-agent",region_name=setting("BEDROCK_REGION","us-east-1"),
                        config=Config(ignore_configured_endpoint_urls=True))
    response=client.start_ingestion_job(knowledgeBaseId=args.knowledge_base_id,dataSourceId=args.data_source_id)
    print("Ingestion requested:",response["ingestionJob"]["ingestionJobId"])


if __name__ == "__main__": main()
