import os
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import agent_graph
from app.api.deps import get_db, rate_limit, verify_api_key
from app.config import settings
from app.crud import (
    create_document,
    create_document_chunks,
    get_analysis_report,
    get_document,
    get_extracted_financials,
    get_financial_ratios,
    update_document_status,
)
from app.db import SessionLocal
from app.schemas import (
    AnalysisRequest,
    AnalysisResponse,
    DocumentResponse,
    FinancialDataResponse,
    ReportResponse,
)
from app.services.llm_service import get_text_embedding
from app.services.pdf_processor import chunk_text, parse_pdf

router = APIRouter(dependencies=[Depends(verify_api_key), Depends(rate_limit)])


async def process_pdf_task(document_id: uuid.UUID, file_path: str):
    """
    Background worker task to extract, chunk, embed, and index a PDF document.
    """
    from app.db import SessionLocal

    async with SessionLocal() as db:
        try:
            # 1. Parse PDF
            pages = parse_pdf(file_path)
            if not pages:
                raise ValueError("PDF contained no text pages.")

            # 2. Chunk text
            chunks = chunk_text(pages)

            # 3. Generate embeddings and format chunk data
            chunks_data = []
            for chunk in chunks:
                embedding = await get_text_embedding(chunk["content"])
                chunks_data.append(
                    {
                        "document_id": document_id,
                        "chunk_index": chunk["chunk_index"],
                        "content": chunk["content"],
                        "embedding": embedding,
                    }
                )

            # 4. Save to PostgreSQL pgvector
            await create_document_chunks(db, chunks_data)

            # 5. Mark document as ready
            await update_document_status(db, document_id, "processed")
        except Exception as e:
            # Mark document as failed
            await update_document_status(db, document_id, f"failed: {str(e)}")


async def run_agent_analysis_task(
    document_id: uuid.UUID,
    company_name: str,
    fiscal_year: str,
):
    """
    Background worker task to invoke the LangGraph analysis agent.
    """
    initial_state = {
        "messages": [],
        "document_id": str(document_id),
        "company_name": company_name,
        "fiscal_year": fiscal_year,
        "plan": "",
        "current_step": "",
        "logs": [],
        "extracted_financials": {},
        "ratios": {},
        "final_report": "",
        "is_verified": False,
        "verification_feedback": "",
    }
    # Invoke StateGraph: Planner -> Tools -> Execution -> Verification -> Report -> End
    await agent_graph.ainvoke(initial_state)

    async with SessionLocal() as db:
        await update_document_status(db, document_id, "complete")


@router.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """
    Uploads a financial PDF report and initiates background processing.
    """
    if not file.filename or not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_size = getattr(file, "size", None)
    if file_size and file_size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="PDF exceeds max upload size.")

    # Ensure upload directory exists
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    # Save file locally
    doc_id = uuid.uuid4()
    filename = f"{doc_id}_{file.filename}"
    file_path = os.path.join(settings.UPLOAD_DIR, filename)

    with open(file_path, "wb") as f:
        f.write(await file.read())

    # Create Document record
    doc = await create_document(db, filename=file.filename, doc_id=doc_id)

    # Add background PDF processing task
    background_tasks.add_task(process_pdf_task, doc_id, file_path)

    return doc


@router.post("/research/analyze", response_model=AnalysisResponse)
async def analyze_document(
    request: AnalysisRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Launches the LangGraph financial analysis agent in the background.
    """
    doc = await get_document(db, request.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    if "failed" in doc.status:
        raise HTTPException(
            status_code=400, detail=f"Document processing failed: {doc.status}"
        )

    if doc.status == "processing":
        raise HTTPException(
            status_code=400,
            detail="Document is still being processed. Please try again shortly.",
        )

    # Update document with metadata and mark analyzing
    await update_document_status(
        db,
        request.document_id,
        "analyzing",
        company_name=request.company_name,
        fiscal_year=request.fiscal_year,
    )

    # Add agent execution task
    background_tasks.add_task(
        run_agent_analysis_task,
        request.document_id,
        request.company_name,
        request.fiscal_year,
    )

    return AnalysisResponse(
        task_id=str(request.document_id),
        status="processing",
        message="LangGraph financial research agent started successfully.",
    )


@router.get("/research/status/{document_id}")
async def get_analysis_status(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    doc = await get_document(db, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"document_id": str(doc.id), "status": doc.status}


@router.get("/reports/{document_id}", response_model=ReportResponse)
async def get_report(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves the final generated financial report for a document.
    """
    report = await get_analysis_report(db, document_id)
    if not report:
        # Check document status
        doc = await get_document(db, document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found.")
        if doc.status == "analyzing":
            return JSONResponse(
                status_code=202,
                content={
                    "status": "processing",
                    "detail": "Report generation in progress.",
                },
            )
        raise HTTPException(status_code=404, detail="Report not generated yet.")

    return report


@router.get("/financials/{document_id}", response_model=FinancialDataResponse)
async def get_financials(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves extracted financial data points and calculated ratios.
    """
    doc = await get_document(db, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    financials = await get_extracted_financials(db, document_id)
    ratios = await get_financial_ratios(db, document_id)

    return FinancialDataResponse(
        document_id=document_id,
        financials=financials,
        ratios=ratios,
    )
