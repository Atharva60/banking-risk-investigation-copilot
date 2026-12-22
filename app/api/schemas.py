"""Public API fields; ownership tokens and draft checkpoints stay internal."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

JobStatus = Literal["QUEUED", "RUNNING", "RETRYABLE", "SUCCEEDED", "FAILED"]


class InvestigationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    case_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class SubmissionResponse(BaseModel):
    job_id: UUID
    case_id: str
    job_status: JobStatus
    dispatch_pending: bool
    reused: bool
    status_url: str
    report_url: str


class JobStatusResponse(BaseModel):
    job_id: UUID
    case_id: str
    job_status: JobStatus
    attempt_count: int
    dispatch_pending: bool
    report_available: bool
    report_status: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["APPROVED", "REJECTED", "CHANGES_REQUESTED"]
    expected_version: int = Field(ge=0)
    comment: str = Field(min_length=1, max_length=3000)


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1, max_length=3000)
