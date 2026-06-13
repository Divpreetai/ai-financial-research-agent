import datetime
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# Document Schemas
class DocumentBase(BaseModel):
    filename: str
    company_name: Optional[str] = None
    fiscal_year: Optional[str] = None
    status: str


class DocumentCreate(DocumentBase):
    pass


class DocumentResponse(DocumentBase):
    id: uuid.UUID
    created_at: datetime.datetime

    class Config:
        from_attributes = True


# Analysis Schemas
class AnalysisRequest(BaseModel):
    document_id: uuid.UUID
    company_name: str = Field(..., description="Name of the company, e.g., HDFC Bank")
    fiscal_year: str = Field(..., description="Fiscal year to analyze, e.g., 2024")


class AnalysisResponse(BaseModel):
    task_id: str
    status: str
    message: str


# Report Schemas
class ReportResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    report_markdown: str
    created_at: datetime.datetime

    class Config:
        from_attributes = True


# Financials & Ratios Response Schemas
class ExtractedFinancialsResponse(BaseModel):
    statement_type: str
    data: Dict[str, Any]
    extracted_at: datetime.datetime

    class Config:
        from_attributes = True


class FinancialRatioResponse(BaseModel):
    ratio_name: str
    value: float
    details: Dict[str, Any]
    calculated_at: datetime.datetime

    class Config:
        from_attributes = True


class FinancialDataResponse(BaseModel):
    document_id: uuid.UUID
    financials: List[ExtractedFinancialsResponse]
    ratios: List[FinancialRatioResponse]

    class Config:
        from_attributes = True
