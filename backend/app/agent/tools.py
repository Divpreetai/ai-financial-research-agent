import json
import uuid
from typing import Any, Dict

from pydantic import BaseModel, Field

from app.crud import (
    create_extracted_financials,
    create_financial_ratio,
    search_similar_chunks,
)
from app.db import SessionLocal
from app.services.llm_service import get_llm_client, get_text_embedding


# Pydantic schema for structured output extraction
class FinancialMetrics(BaseModel):
    revenue: float = Field(
        ..., description="Total revenue or top-line sales for the fiscal year"
    )
    operating_income: float = Field(
        ..., description="Operating income / EBIT for the fiscal year"
    )
    net_income: float = Field(
        ..., description="Net income or profit after tax for the fiscal year"
    )
    total_assets: float = Field(
        ..., description="Total assets on the balance sheet at fiscal year end"
    )
    total_liabilities: float = Field(
        ..., description="Total liabilities on the balance sheet at fiscal year end"
    )
    shareholder_equity: float = Field(
        ..., description="Total shareholder's equity / Net worth"
    )
    total_debt: float = Field(
        ..., description="Total debt (long term + short term borrowing)"
    )
    current_assets: float = Field(..., description="Total current assets")
    current_liabilities: float = Field(..., description="Total current liabilities")
    operating_cash_flow: float = Field(
        ..., description="Cash flow from operating activities"
    )


async def search_document_tool(query: str, document_id: str, limit: int = 5) -> str:
    """
    Search the document using semantic vector search for chunks matching the query.
    """
    try:
        embedding = await get_text_embedding(query)
        doc_uuid = uuid.UUID(document_id)

        async with SessionLocal() as db:
            chunks = await search_similar_chunks(db, doc_uuid, embedding, limit)
            if not chunks:
                return f"No matching chunks found in document for query: '{query}'"

            result = []
            for c in chunks:
                result.append(
                    f"--- [Page {c.page_num}, Chunk {c.chunk_index}] ---\n{c.content}"
                )
            return "\n\n".join(result)
    except Exception as e:
        return f"Error searching document: {str(e)}"


async def extract_financials_tool(
    document_id: str,
    company_name: str,
    fiscal_year: str,
) -> Dict[str, Any]:
    """
    Searches the PDF and extracts structured financial statement figures.
    """
    doc_uuid = uuid.UUID(document_id)

    # 1. Search for Balance Sheet, Income Statement, and Cash Flow text in the doc
    search_queries = [
        (
            "Balance sheet assets liabilities shareholder equity debt current "
            "assets current liabilities"
        ),
        "Income statement revenue sales profit net income operating income tax",
        "Cash flow statement cash flow from operating activities operations",
    ]

    context_chunks = []
    for query in search_queries:
        res = await search_document_tool(query, document_id, limit=3)
        context_chunks.append(res)

    context_text = "\n\n".join(context_chunks)

    # 2. Call OpenAI with structured output schema to extract fields
    llm = get_llm_client(temperature=0.0)
    structured_llm = llm.with_structured_output(FinancialMetrics)

    prompt = (
        "You are a professional financial analyst. Based on the following "
        f"financial report snippets for {company_name} in fiscal year "
        f"{fiscal_year}, extract the key financial metrics. Ensure all values "
        "are in the exact unit specified in the document. Do not mix up "
        "millions, billions, or crores. "
        "If a metric is not found, input 0.0.\n\n"
        f"snippets:\n{context_text}"
    )

    extracted: FinancialMetrics = await structured_llm.ainvoke(prompt)
    extracted_dict = extracted.model_dump()

    # 3. Store extracted financials in the database
    async with SessionLocal() as db:
        await create_extracted_financials(db, doc_uuid, "general", extracted_dict)

    return extracted_dict


async def calculate_ratios_tool(
    document_id: str,
    financials: Dict[str, Any],
) -> Dict[str, float]:
    """
    Deterministically calculates ratios from extracted financial statements.
    """
    doc_uuid = uuid.UUID(document_id)

    # Safely extract values
    rev = financials.get("revenue", 0.0)
    net_inc = financials.get("net_income", 0.0)
    equity = financials.get("shareholder_equity", 0.0)
    debt = financials.get("total_debt", 0.0)
    curr_assets = financials.get("current_assets", 0.0)
    curr_liab = financials.get("current_liabilities", 0.0)

    ratios = {}

    # 1. Current Ratio (Current Assets / Current Liabilities)
    if curr_liab > 0:
        ratios["current_ratio"] = round(curr_assets / curr_liab, 4)
        curr_ratio_details = {
            "formula": "Current Assets / Current Liabilities",
            "numerator": curr_assets,
            "denominator": curr_liab,
        }
    else:
        ratios["current_ratio"] = 0.0
        curr_ratio_details = {
            "formula": "Current Assets / Current Liabilities",
            "error": "Current Liabilities is zero or missing",
        }

    # 2. Return on Equity (ROE) (Net Income / Shareholder Equity)
    if equity > 0:
        ratios["return_on_equity"] = round(net_inc / equity, 4)
        roe_details = {
            "formula": "Net Income / Shareholder Equity",
            "numerator": net_inc,
            "denominator": equity,
        }
    else:
        ratios["return_on_equity"] = 0.0
        roe_details = {
            "formula": "Net Income / Shareholder Equity",
            "error": "Shareholder Equity is zero or missing",
        }

    # 3. Debt to Equity (Total Debt / Shareholder Equity)
    if equity > 0:
        ratios["debt_to_equity"] = round(debt / equity, 4)
        debt_eq_details = {
            "formula": "Total Debt / Shareholder Equity",
            "numerator": debt,
            "denominator": equity,
        }
    else:
        ratios["debt_to_equity"] = 0.0
        debt_eq_details = {
            "formula": "Total Debt / Shareholder Equity",
            "error": "Shareholder Equity is zero or missing",
        }

    # 4. Net Profit Margin (Net Income / Revenue)
    if rev > 0:
        ratios["net_profit_margin"] = round(net_inc / rev, 4)
        margin_details = {
            "formula": "Net Income / Revenue",
            "numerator": net_inc,
            "denominator": rev,
        }
    else:
        ratios["net_profit_margin"] = 0.0
        margin_details = {
            "formula": "Net Income / Revenue",
            "error": "Revenue is zero or missing",
        }

    # Save ratios to database
    async with SessionLocal() as db:
        await create_financial_ratio(
            db, doc_uuid, "current_ratio", ratios["current_ratio"], curr_ratio_details
        )
        await create_financial_ratio(
            db, doc_uuid, "return_on_equity", ratios["return_on_equity"], roe_details
        )
        await create_financial_ratio(
            db, doc_uuid, "debt_to_equity", ratios["debt_to_equity"], debt_eq_details
        )
        await create_financial_ratio(
            db,
            doc_uuid,
            "net_profit_margin",
            ratios["net_profit_margin"],
            margin_details,
        )

    return ratios


async def generate_summary_tool(
    document_id: str,
    company_name: str,
    fiscal_year: str,
    financials: Dict[str, Any],
    ratios: Dict[str, float],
) -> str:
    """
    Generates a Markdown report from financials, ratios, and commentary.
    """
    # Create tables
    fin_table = (
        "| Financial Metric | Value |\n"
        "| :--- | :--- |\n"
        f"| Revenue | {financials.get('revenue', 0.0):,} |\n"
        f"| Operating Income | {financials.get('operating_income', 0.0):,} |\n"
        f"| Net Income | {financials.get('net_income', 0.0):,} |\n"
        f"| Total Assets | {financials.get('total_assets', 0.0):,} |\n"
        f"| Total Liabilities | {financials.get('total_liabilities', 0.0):,} |\n"
        f"| Shareholder Equity | {financials.get('shareholder_equity', 0.0):,} |\n"
        f"| Total Debt | {financials.get('total_debt', 0.0):,} |\n"
        f"| Current Assets | {financials.get('current_assets', 0.0):,} |\n"
        f"| Current Liabilities | {financials.get('current_liabilities', 0.0):,} |\n"
        f"| Operating Cash Flow | {financials.get('operating_cash_flow', 0.0):,} |\n"
    )

    ratio_table = (
        "| Financial Ratio | Value | Formula Used |\n"
        "| :--- | :--- | :--- |\n"
        f"| Current Ratio | {ratios.get('current_ratio', 0.0)} | "
        "Current Assets / Current Liabilities |\n"
        "| Return on Equity (ROE) | "
        f"{ratios.get('return_on_equity', 0.0) * 100:.2f}% | "
        "Net Income / Shareholder Equity |\n"
        f"| Debt to Equity | {ratios.get('debt_to_equity', 0.0)} | "
        "Total Debt / Shareholder Equity |\n"
        "| Net Profit Margin | "
        f"{ratios.get('net_profit_margin', 0.0) * 100:.2f}% | "
        "Net Income / Revenue |\n"
    )

    # Generate commentary using LLM
    llm = get_llm_client(temperature=0.3)
    prompt = (
        "You are a Senior Financial Research Analyst. Write a detailed, "
        "professional-grade executive summary and financial analysis report "
        f"for {company_name} (FY {fiscal_year}) based on the extracted figures "
        "and calculated ratios below.\n\n"
        f"Extracted Financial Data:\n{json.dumps(financials, indent=2)}\n\n"
        f"Calculated Financial Ratios:\n{json.dumps(ratios, indent=2)}\n\n"
        "Requirements:\n"
        "1. Format the output in Markdown with clean headings.\n"
        "2. Include an 'Executive Summary', 'Financial Performance Analysis', "
        "'Liquidity & Solvency Analysis', and 'Profitability Assessment'.\n"
        "3. Provide insightful analysis explaining what the ratios suggest "
        "about the company's health.\n"
        "4. Integrate the tables provided below into their respective sections:\n\n"
        f"Financials Table:\n{fin_table}\n\n"
        f"Ratios Table:\n{ratio_table}\n"
    )

    response = await llm.ainvoke(prompt)
    report_markdown = response.content

    return report_markdown
