"""Environment configuration shared by local processes and ECS tasks."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if os.getenv("ENVIRONMENT", "local") == "local" and os.getenv("MCP_SCOPED_PROCESS") != "1":
    load_dotenv(ROOT / ".env")


def setting(name, default=None):
    return os.getenv(name, default)


def merchant_id():
    from app.context import merchant
    return merchant.get()
