"""Trusted per-job tenant context; models do not choose their tenant."""
from contextlib import contextmanager
from contextvars import ContextVar

merchant = ContextVar("merchant", default="MERCHANT-001")


@contextmanager
def merchant_scope(merchant_id):
    token = merchant.set(merchant_id)
    try:
        yield
    finally:
        merchant.reset(token)
