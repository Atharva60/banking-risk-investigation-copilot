"""AWS SDK connections: local endpoints or the normal AWS credential chain."""
import boto3
from botocore.config import Config
from app.config import setting

AWS_REGION = setting("AWS_REGION", "eu-west-2")
environment = setting("ENVIRONMENT", "local")
LOCALSTACK_ENDPOINT = setting("AWS_ENDPOINT_URL", "http://localhost:4566" if environment == "local" else None)
if environment != "local" and LOCALSTACK_ENDPOINT:
    raise ValueError("AWS deployment must not use the LocalStack endpoint.")
local_session = boto3.Session(region_name=AWS_REGION, **(
    {"aws_access_key_id": "test", "aws_secret_access_key": "test", "aws_session_token": "test"}
    if environment == "local" else {}
))
client_config = Config(connect_timeout=3, read_timeout=10, retries={"mode": "standard", "max_attempts": 2})
dynamodb = local_session.resource("dynamodb", endpoint_url=LOCALSTACK_ENDPOINT, config=client_config)
raw_dynamodb = local_session.client("dynamodb", endpoint_url=LOCALSTACK_ENDPOINT, config=client_config)
s3 = local_session.client("s3", endpoint_url=LOCALSTACK_ENDPOINT, config=Config(
    connect_timeout=3, read_timeout=10, retries={"mode": "standard", "max_attempts": 2},
    s3={"addressing_style": "path" if environment == "local" else "auto"}))
sqs = local_session.client("sqs", endpoint_url=LOCALSTACK_ENDPOINT, config=Config(
    connect_timeout=3, read_timeout=20, retries={"mode": "standard", "max_attempts": 2}))
