"""Create private configuration for the temporary EC2 learning deployment."""

import getpass
import json
import os
import secrets
import subprocess
import re
from pathlib import Path


def main():
    destination = Path('/opt/banking-risk/.env.learning')
    if destination.exists():
        raise SystemExit('Configuration already exists; leaving it unchanged.')
    account_id = subprocess.check_output(
        ['aws', 'sts', 'get-caller-identity', '--query', 'Account',
         '--output', 'text', '--region', 'us-east-1'], text=True,
    ).strip()
    if not re.fullmatch(r'\d{12}', account_id):
        raise SystemExit('Could not determine a valid AWS account ID.')
    gemini_key = getpass.getpass('Paste your Gemini API key (hidden): ').strip()
    if not gemini_key:
        raise SystemExit('No key entered; no file created.')
    grants = {secrets.token_hex(32): {
        'merchant_id': 'MERCHANT-001',
        'actor_id': 'learning-reviewer',
        'role': 'reviewer',
    }}
    values = {
        'AWS_ACCOUNT_ID': account_id,
        'CASE_TABLE': 'banking-risk-learning-cases',
        'JOB_TABLE': 'banking-risk-learning-jobs',
        'AUDIT_TABLE': 'banking-risk-learning-audit',
        'REPORT_BUCKET': f'banking-risk-learning-{account_id}-us-east-1-evidence',
        'QUEUE_URL': f'https://sqs.us-east-1.amazonaws.com/{account_id}/banking-risk-learning-jobs',
        'PG_ADMIN_PASSWORD': secrets.token_hex(24),
        'PG_READER_PASSWORD': secrets.token_hex(24),
        'GEMINI_API_KEY': gemini_key,
        'API_TOKENS_JSON': json.dumps(grants),
    }
    if any("'" in value or '\n' in value or '\r' in value
           for value in values.values()):
        raise SystemExit('Unsupported character; no file created.')
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as handle:
        for name, value in values.items():
            handle.write(f"{name}='{value}'\n")
    print('Private configuration saved. No secrets printed.')


if __name__ == '__main__':
    main()
