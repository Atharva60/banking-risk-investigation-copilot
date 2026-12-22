"""Small bearer-token identity adapter; tokens injected through Secrets Manager in AWS."""
import json
import secrets
from dataclasses import dataclass
from fastapi import HTTPException, Request
from app.config import setting


@dataclass(frozen=True)
class Principal:
    merchant_id: str
    actor_id: str
    role: str


def authenticate(request: Request):
    anonymous = setting("ALLOW_ANONYMOUS_DEMO", "true").lower() == "true"
    if anonymous and setting("ENVIRONMENT", "local") == "local":
        return Principal("MERCHANT-001", "local-analyst", "reviewer")
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required.", headers={"WWW-Authenticate": "Bearer"})
    token = header[7:]
    grants = json.loads(setting("API_TOKENS_JSON", "{}"))
    for expected, grant in grants.items():
        if secrets.compare_digest(token, expected):
            return Principal(**grant)
    raise HTTPException(401, "Invalid bearer token.", headers={"WWW-Authenticate": "Bearer"})
