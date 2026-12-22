"""FastAPI entry point. Bind this synthetic single-merchant demo to loopback."""

import logging
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, Header, Request, Response, HTTPException
from app.security import authenticate
from app.services.reviews import ReviewService
from app.services.pdf_report import render_pdf
from app.api.schemas import ReviewRequest, FeedbackRequest
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.schemas import (
    HealthResponse, InvestigationRequest, JobStatusResponse, SubmissionResponse,
)
from app.services.investigation_service import (
    CaseNotFound, DispatchLoop, InvestigationService, JobNotFound,
    ReportNotReady, ReportUnavailable,
)
from app.services.job_store import IdempotencyConflict

log = logging.getLogger(__name__)


bearer = HTTPBearer(auto_error=False)


def get_service(request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> InvestigationService:
    principal = authenticate(request)
    base = request.app.state.investigations
    return InvestigationService(store=base.store, queue_url=base.queue_url,
        queue_client=base.queue_client, object_client=base.object_client, report_bucket=base.report_bucket,
        merchant_id=principal.merchant_id, actor_id=principal.actor_id, role=principal.role)


def create_app(*, service=None, start_dispatcher=True, dispatch_interval=5):
    @asynccontextmanager
    async def lifespan(app):
        dispatcher = DispatchLoop(app.state.investigations, dispatch_interval)
        if start_dispatcher:
            dispatcher.start()
        try:
            yield
        finally:
            if start_dispatcher:
                dispatcher.stop()

    app = FastAPI(
        title="Banking Risk Investigation API",
        description=(
            "Synthetic banking risk and representment drafts. Asynchronous processing, "
            "merchant-scoped bearer access, and versioned analyst review."
        ),
        version="0.1.0", lifespan=lifespan,
    )
    app.state.investigations = service or InvestigationService()

    @app.exception_handler(CaseNotFound)
    async def case_not_found(request, error):
        return JSONResponse(status_code=404, content={"detail": "Case not found."})

    @app.exception_handler(JobNotFound)
    async def job_not_found(request, error):
        return JSONResponse(status_code=404, content={"detail": "Investigation not found."})

    @app.exception_handler(IdempotencyConflict)
    async def idempotency_conflict(request, error):
        return JSONResponse(status_code=409, content={"detail": "Idempotency key conflicts with an existing request."})

    @app.exception_handler(ReportNotReady)
    async def report_not_ready(request, error):
        return JSONResponse(status_code=409, content={"detail": {
            "code": "report_not_ready", "job_status": error.job_status,
        }})

    async def backend_unavailable(request, error):
        log.warning("Backend operation failed error=%s", type(error).__name__)
        return JSONResponse(status_code=503, content={"detail": "Storage temporarily unavailable."},
                            headers={"Retry-After": "5"})

    for error_type in (BotoCoreError, ClientError, ReportUnavailable):
        app.add_exception_handler(error_type, backend_unavailable)

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health():
        """Process liveness only; this does not prove dependency readiness."""
        return {"status": "ok"}

    @app.post("/investigations", status_code=202, response_model=SubmissionResponse,
              tags=["Investigations"])
    def submit_investigation(
        body: InvestigationRequest,
        response: Response,
        service: Annotated[InvestigationService, Depends(get_service)],
        idempotency_key: Annotated[str, Header(
            alias="Idempotency-Key", min_length=8, max_length=128,
            pattern=r"^[A-Za-z0-9._:-]+$",
            description="Reuse the same key for retries of one logical submission.",
        )],
    ):
        """Persist a request, attempt dispatch, and return without running the agent.

        If dispatch_pending is true, the API's background dispatcher retries SQS
        publication. Keep the API running, or restart it, for dispatch recovery.
        """
        result = service.submit(body.case_id, idempotency_key)
        job_id = result["job"]["job_id"]
        status_url = f"/investigations/{job_id}/status"
        response.headers["Location"] = status_url
        return {
            "job_id": job_id, "case_id": body.case_id,
            "job_status": result["job_status"],
            "dispatch_pending": result["dispatch_pending"], "reused": result["reused"],
            "status_url": status_url, "report_url": f"/investigations/{job_id}/report",
        }

    @app.get("/investigations/{job_id}/status", response_model=JobStatusResponse,
             tags=["Investigations"])
    def investigation_status(
        job_id: UUID, service: Annotated[InvestigationService, Depends(get_service)],
    ):
        job = service.get_job(str(job_id))
        available = job["job_status"] == "SUCCEEDED" and bool(job.get("report"))
        return {
            "job_id": job_id, "case_id": job["case_id"], "job_status": job["job_status"],
            "attempt_count": int(job.get("attempt_count", 0)),
            "dispatch_pending": job.get("dispatch_pending", False),
            "report_available": available,
            "report_status": job.get("report", {}).get("report_status") if available else None,
        }

    @app.get("/investigations/{job_id}/report", response_class=PlainTextResponse,
             tags=["Investigations"])
    def investigation_report(
        job_id: UUID, service: Annotated[InvestigationService, Depends(get_service)],
    ):
        return PlainTextResponse(
            service.read_report(str(job_id)), media_type="text/markdown",
            headers={"X-Report-Status": "PENDING_HUMAN_REVIEW", "Cache-Control": "no-store"},
        )

    @app.get("/investigations/{job_id}/report.pdf", tags=["Reports"])
    def report_pdf(job_id: UUID, service: Annotated[InvestigationService, Depends(get_service)]):
        job = service.get_job(str(job_id))
        content = render_pdf(service.read_report(str(job_id)), job.get("review_status", "PENDING_HUMAN_REVIEW"))
        return Response(content, media_type="application/pdf", headers={
            "Content-Disposition": f'attachment; filename="{job_id}.pdf"', "Cache-Control": "no-store"})

    @app.get("/investigations/{job_id}/draft", tags=["Reports"])
    def structured_draft(job_id: UUID, service: Annotated[InvestigationService, Depends(get_service)]):
        import json
        job = service.get_job(str(job_id))
        key = job.get("report", {}).get("structured_key")
        prefix = f"{service.merchant_id}/{job['case_id']}/reports/"
        if job["job_status"] != "SUCCEEDED" or not key:
            raise HTTPException(409, "No structured draft is available for this job.")
        if not key.startswith(prefix):
            raise HTTPException(503, "Unexpected report location.")
        result = service.object_client.get_object(Bucket=service.report_bucket, Key=key)
        with result["Body"] as body:
            draft = json.load(body)
        return {"report": draft, "review_status": job.get("review_status", "PENDING_HUMAN_REVIEW"),
                "review_version": int(job.get("review_version", 0))}

    @app.post("/investigations/{job_id}/review", tags=["Analyst review"])
    def review(job_id: UUID, body: ReviewRequest, service: Annotated[InvestigationService, Depends(get_service)]):
        if service.role != "reviewer":
            raise HTTPException(403, "Reviewer role required.")
        try:
            return ReviewService(service).record(str(job_id), body.decision, body.expected_version, body.comment)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        except ClientError as error:
            if error.response["Error"]["Code"] == "TransactionCanceledException":
                raise HTTPException(409, "Review version changed; refresh and retry.") from error
            raise

    @app.post("/investigations/{job_id}/feedback", tags=["Analyst review"])
    def feedback(job_id: UUID, body: FeedbackRequest, service: Annotated[InvestigationService, Depends(get_service)]):
        return ReviewService(service).feedback(str(job_id), body.rating, body.comment)

    @app.get("/investigations/{job_id}/audit", tags=["Analyst review"])
    def audit(job_id: UUID, service: Annotated[InvestigationService, Depends(get_service)]):
        return ReviewService(service).history(str(job_id))

    return app


app = create_app()
