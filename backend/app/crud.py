import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AnalysisReport,
    Document,
    DocumentChunk,
    ExtractedFinancials,
    FinancialRatio,
)


# Document CRUD
async def create_document(
    db: AsyncSession,
    filename: str,
    company_name: Optional[str] = None,
    fiscal_year: Optional[str] = None,
    doc_id: Optional[uuid.UUID] = None,
) -> Document:
    db_doc = Document(
        filename=filename,
        company_name=company_name,
        fiscal_year=fiscal_year,
        status="processing",
    )
    if doc_id is not None:
        db_doc.id = doc_id
    db.add(db_doc)
    await db.commit()
    await db.refresh(db_doc)
    return db_doc


async def get_document(db: AsyncSession, document_id: uuid.UUID) -> Optional[Document]:
    result = await db.execute(select(Document).where(Document.id == document_id))
    return result.scalars().first()


async def update_document_status(
    db: AsyncSession,
    document_id: uuid.UUID,
    status: str,
    company_name: Optional[str] = None,
    fiscal_year: Optional[str] = None,
) -> Optional[Document]:
    db_doc = await get_document(db, document_id)
    if db_doc:
        db_doc.status = status
        if company_name:
            db_doc.company_name = company_name
        if fiscal_year:
            db_doc.fiscal_year = fiscal_year
        db.add(db_doc)
        await db.commit()
        await db.refresh(db_doc)
    return db_doc


# Document Chunk CRUD
async def create_document_chunks(
    db: AsyncSession,
    chunks_data: List[Dict[str, Any]],
) -> None:
    for chunk in chunks_data:
        db_chunk = DocumentChunk(
            document_id=chunk["document_id"],
            chunk_index=chunk["chunk_index"],
            content=chunk["content"],
            embedding=chunk["embedding"],
        )
        db.add(db_chunk)
    await db.commit()


async def search_similar_chunks(
    db: AsyncSession,
    document_id: uuid.UUID,
    query_embedding: List[float],
    limit: int = 5,
) -> List[DocumentChunk]:
    stmt = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


# Extracted Financials CRUD
async def create_extracted_financials(
    db: AsyncSession,
    document_id: uuid.UUID,
    statement_type: str,
    data: Dict[str, Any],
) -> ExtractedFinancials:
    db_fin = ExtractedFinancials(
        document_id=document_id,
        statement_type=statement_type,
        data=data,
    )
    db.add(db_fin)
    await db.commit()
    await db.refresh(db_fin)
    return db_fin


async def get_extracted_financials(
    db: AsyncSession,
    document_id: uuid.UUID,
) -> List[ExtractedFinancials]:
    result = await db.execute(
        select(ExtractedFinancials).where(
            ExtractedFinancials.document_id == document_id
        )
    )
    return list(result.scalars().all())


# Financial Ratios CRUD
async def create_financial_ratio(
    db: AsyncSession,
    document_id: uuid.UUID,
    ratio_name: str,
    value: float,
    details: Dict[str, Any],
) -> FinancialRatio:
    db_ratio = FinancialRatio(
        document_id=document_id,
        ratio_name=ratio_name,
        value=value,
        details=details,
    )
    db.add(db_ratio)
    await db.commit()
    await db.refresh(db_ratio)
    return db_ratio


async def get_financial_ratios(
    db: AsyncSession,
    document_id: uuid.UUID,
) -> List[FinancialRatio]:
    result = await db.execute(
        select(FinancialRatio).where(FinancialRatio.document_id == document_id)
    )
    return list(result.scalars().all())


# Analysis Report CRUD
async def create_analysis_report(
    db: AsyncSession,
    document_id: uuid.UUID,
    report_markdown: str,
) -> AnalysisReport:
    # Delete existing report for the document if any
    existing = await db.execute(
        select(AnalysisReport).where(AnalysisReport.document_id == document_id)
    )
    existing_report = existing.scalars().first()
    if existing_report:
        await db.delete(existing_report)

    db_report = AnalysisReport(
        document_id=document_id,
        report_markdown=report_markdown,
    )
    db.add(db_report)
    await db.commit()
    await db.refresh(db_report)
    return db_report


async def get_analysis_report(
    db: AsyncSession,
    document_id: uuid.UUID,
) -> Optional[AnalysisReport]:
    result = await db.execute(
        select(AnalysisReport).where(AnalysisReport.document_id == document_id)
    )
    return result.scalars().first()
