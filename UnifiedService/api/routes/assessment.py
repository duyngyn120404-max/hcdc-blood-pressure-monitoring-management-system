"""Assessment endpoints — healthcare report pipeline."""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from langchain_core.messages import HumanMessage, SystemMessage

from api.auth import get_current_user
from models.clinic.healthcare_report import AskReportRequest, AskReportResponse, AssessmentComparisonResponse, GenerateReportRequest, GenerateReportResponse, LatestReportResponse
from observability import langfuse_client
from repositories import AssessmentRepository
from services.healthcare_report_service import HealthcareReportService

logger = logging.getLogger(__name__)

router = APIRouter()

_REPORT_QA_SYSTEM = """\
You are a personal healthcare assistant. You have access to the patient's healthcare report below.
Use ONLY the data in the report to answer the user's question.
If the report does not contain enough information to answer, say so clearly.
Be concise, factual, and use plain language the patient can understand.
Respond in the same language as the user's message."""


def _get_report_service(request: Request) -> HealthcareReportService:
    repo = AssessmentRepository(request.app.state.db_pool)
    return HealthcareReportService(repo)


def _to_public_report(report: dict | None) -> dict | None:
    if not report:
        return None
    classification = report.get("classification") or {}
    risk_assessment = report.get("risk") or report.get("risk_assessment") or {}
    ml_risk = report.get("ml_risk") or {}
    return {
        "id": report.get("id"),
        "weekStart": report.get("week_start"),
        "weekEnd": report.get("week_end"),
        "createdAt": report.get("created_at"),
        "updatedAt": report.get("updated_at"),
        "classification": {
            "bpCategory": classification.get("bp_category"),
            "bpStage": classification.get("bp_stage"),
            "phenotype": classification.get("phenotype"),
            "sourceUsed": classification.get("source_used"),
            "confidence": classification.get("confidence"),
            "dataSource": classification.get("data_source"),
            "dataTimestamp": classification.get("data_timestamp"),
            "averages": classification.get("averages"),
            "measurementQuality": classification.get("measurement_quality"),
        },
        "clinicalReasoning": report.get("clinical_reasoning"),
        "risk": {
            "riskLevel": risk_assessment.get("risk_level"),
            "recommendation": risk_assessment.get("recommendation"),
            "explanation": risk_assessment.get("explanation"),
            "confidence": risk_assessment.get("confidence"),
            "dataSource": risk_assessment.get("data_source"),
            "dataTimestamp": risk_assessment.get("data_timestamp"),
        } if risk_assessment else None,
        "mlRisk": {
            "riskScore": ml_risk.get("risk_score"),
            "riskLabel": ml_risk.get("risk_label"),
            "modelVersion": ml_risk.get("model_version"),
        } if ml_risk else None,
        "clinicalFacts": report.get("clinical_facts"),
        "protocolCheck": report.get("protocol_check"),
        "pipelineRan": report.get("pipeline_ran", False),
    }


@router.post(
    "/generate_healthcare_report",
    summary="Run full clinic engine pipeline and return the structured report",
    response_model=GenerateReportResponse,
)
async def generate_healthcare_report(
    body: GenerateReportRequest,
    svc: HealthcareReportService = Depends(_get_report_service),
    user_id: str = Depends(get_current_user),
) -> GenerateReportResponse:
    """
    Pipeline:
      1. Run Stage 1 on provided readings (if any) → BP classification
      2. If bp_category == 'hypertension' → run Stage 2 → cardiovascular risk
      3. Fetch all stored clinical data for the user
      4. Build and return structured JSON report (no LLM call)
    """
    try:
        with langfuse_client.trace_context(
            user_id=user_id,
            tags=["healthcare_report", "production"],
            trace_name="generate_healthcare_report",
        ):
            report = await svc.generate(user_id=user_id, readings=[])
            return GenerateReportResponse(
                report=report,
                pipeline_ran=report.get("pipeline_ran", False),
            )
    except Exception as exc:
        logger.exception("generate_healthcare_report failed for user=%s", user_id)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post(
    "/healthcare_report/ask",
    summary="Answer a question based on the latest stored healthcare report",
    response_model=AskReportResponse,
)
async def ask_healthcare_report(
    request: Request,
    body: AskReportRequest,
    user_id: str = Depends(get_current_user),
) -> AskReportResponse:
    try:
        repo = AssessmentRepository(request.app.state.db_pool)
        report = await repo.fetch_healthcare_data(user_id)
        if not report:
            raise HTTPException(status_code=404, detail="No healthcare report found. Generate one first.")

        with langfuse_client.trace_context(
            user_id=user_id,
            tags=["healthcare_report", "ask", "production"],
            trace_name="ask_healthcare_report",
        ):
            llm = request.app.state.llm
            lf_handler = langfuse_client.get_langchain_handler()
            llm_traced = llm.bind(callbacks=[lf_handler]) if lf_handler else llm

            report_json = json.dumps(report, ensure_ascii=False, indent=2)
            system = f"{_REPORT_QA_SYSTEM}\n\n<healthcare_report>\n{report_json}\n</healthcare_report>"
            messages = [SystemMessage(content=system), HumanMessage(content=body.query)]

            langfuse_client.set_trace_io(input=body.query)
            response = await llm_traced.ainvoke(messages)
            langfuse_client.set_trace_io(output=response.content)

            return AskReportResponse(answer=response.content, report=report)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("ask_healthcare_report failed for user=%s", user_id)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/healthcare_report",
    summary="Fetch the latest stored healthcare report without running the pipeline",
    response_model=LatestReportResponse,
)
async def get_latest_healthcare_report(
    request: Request,
    svc: HealthcareReportService = Depends(_get_report_service),
    user_id: str = Depends(get_current_user),
) -> LatestReportResponse:
    try:
        repo = AssessmentRepository(request.app.state.db_pool)
        report = await repo.fetch_latest_healthcare_report(user_id)
    except Exception:
        report = None
    return LatestReportResponse(report=report)


@router.get("/reports/latest")
async def get_latest_report_alias(
    request: Request,
    user_id: str = Depends(get_current_user),
) -> dict:
    repo = AssessmentRepository(request.app.state.db_pool)
    try:
        report = await repo.fetch_latest_healthcare_report(user_id)
    except Exception:
        report = None
    return {"report": _to_public_report(report)}


@router.get("/reports")
async def list_reports_alias(
    request: Request,
    from_date: str | None = Query(default=None, alias="fromDate"),
    to_date: str | None = Query(default=None, alias="toDate"),
    user_id: str = Depends(get_current_user),
) -> dict:
    repo = AssessmentRepository(request.app.state.db_pool)
    try:
        reports = await repo.fetch_healthcare_reports(user_id, from_date=from_date, to_date=to_date)
    except Exception:
        logger.exception("list reports failed for user=%s", user_id)
        reports = []
    return {"reports": [_to_public_report(report) for report in reports if report]}


@router.post("/reports")
async def generate_report_alias(
    request: Request,
    svc: HealthcareReportService = Depends(_get_report_service),
    user_id: str = Depends(get_current_user),
) -> dict:
    try:
        report = await svc.generate(user_id=user_id, readings=[])
    except Exception as exc:
        logger.exception("generate report alias failed for user=%s", user_id)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"report": _to_public_report(report)}


@router.get(
    "/assessment_comparison",
    summary="Compare the two most recent assessment sessions",
    response_model=AssessmentComparisonResponse,
)
async def get_assessment_comparison(
    request: Request,
    session_a_id: str | None = None,
    session_b_id: str | None = None,
    user_id: str = Depends(get_current_user),
) -> AssessmentComparisonResponse:
    repo = AssessmentRepository(request.app.state.db_pool)
    result = await repo.fetch_assessment_comparison(user_id, session_a_id, session_b_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Not enough assessment sessions to compare.")
    return AssessmentComparisonResponse(**result)
