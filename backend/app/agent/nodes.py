import uuid

from langchain_core.messages import AIMessage

from app.agent.state import AgentState
from app.agent.tools import (
    calculate_ratios_tool,
    extract_financials_tool,
    generate_summary_tool,
)
from app.crud import create_analysis_report, update_document_status
from app.db import SessionLocal


async def planner_node(state: AgentState) -> dict:
    """
    Formulates or updates the execution plan from state and verifier feedback.
    """
    logs = state.get("logs", [])
    feedback = state.get("verification_feedback", "")

    # Check if we have feedback from the verifier
    if feedback:
        plan_update = f"Adjusting plan due to verification failure: {feedback}"
        logs.append(plan_update)

        # Decide step based on feedback details
        if "financials" in feedback.lower() or "metrics" in feedback.lower():
            current_step = "extract"
        elif "ratio" in feedback.lower() or "calculation" in feedback.lower():
            current_step = "calculate"
        else:
            current_step = "summarize"

        return {
            "current_step": current_step,
            "logs": logs,
            "verification_feedback": "",  # clear feedback once plan is adjusted
        }

    # Determine the step based on data completeness
    if not state.get("extracted_financials"):
        current_step = "extract"
        plan = "Step 1: Extract core financial statements from PDF snippets."
    elif not state.get("ratios"):
        current_step = "calculate"
        plan = (
            "Step 2: Calculate financial ratios "
            "(Current Ratio, ROE, Debt/Equity, NPM) from extracted financials."
        )
    elif not state.get("final_report"):
        current_step = "summarize"
        plan = "Step 3: Generate detailed analytical report in Markdown format."
    else:
        current_step = "verify"
        plan = "Step 4: Verify financial ratios and report content consistency."

    logs.append(f"Planner selected step: '{current_step}'. Current Plan: {plan}")

    return {
        "current_step": current_step,
        "plan": plan,
        "logs": logs,
    }


async def execution_node(state: AgentState) -> dict:
    """
    Executes the appropriate tool based on the current step chosen by the planner.
    """
    current_step = state.get("current_step")
    doc_id = state.get("document_id")
    company = state.get("company_name")
    year = state.get("fiscal_year")
    logs = state.get("logs", [])

    logs.append(f"Executing step '{current_step}'...")

    if current_step == "extract":
        # Extract financials using LLM
        financials = await extract_financials_tool(doc_id, company, year)
        logs.append("Financial data extraction complete.")
        return {
            "extracted_financials": financials,
            "logs": logs,
            "messages": [
                AIMessage(
                    content=f"Successfully extracted financials for {company} ({year})."
                )
            ],
        }

    elif current_step == "calculate":
        # Calculate ratios deterministically
        financials = state.get("extracted_financials", {})
        ratios = await calculate_ratios_tool(doc_id, financials)
        logs.append("Financial ratio calculations complete.")
        return {
            "ratios": ratios,
            "logs": logs,
            "messages": [
                AIMessage(
                    content=f"Successfully calculated ratios for {company} ({year})."
                )
            ],
        }

    elif current_step == "summarize":
        # Generate summary report using LLM
        financials = state.get("extracted_financials", {})
        ratios = state.get("ratios", {})
        report = await generate_summary_tool(doc_id, company, year, financials, ratios)
        logs.append("Markdown summary report generation complete.")
        return {
            "final_report": report,
            "logs": logs,
            "messages": [
                AIMessage(content="Successfully generated draft summary report.")
            ],
        }

    logs.append(f"No execution needed for step '{current_step}'.")
    return {"logs": logs}


async def verifier_node(state: AgentState) -> dict:
    """
    Verifies the accuracy of calculated ratios and ensures the final report is complete.
    """
    logs = state.get("logs", [])
    financials = state.get("extracted_financials", {})
    ratios = state.get("ratios", {})
    report = state.get("final_report", "")

    logs.append("Running verification checks...")

    # 1. Check if financials are populated
    if not financials or all(val == 0.0 for val in financials.values()):
        logs.append(
            "Verification Failed: Extracted financials are missing or all zero."
        )
        return {
            "is_verified": False,
            "verification_feedback": (
                "Extracted financial metrics are empty or all zero. "
                "Verify document data extraction."
            ),
            "logs": logs,
        }

    # 2. Check if ratios were computed
    if not ratios:
        logs.append("Verification Failed: Financial ratios were not computed.")
        return {
            "is_verified": False,
            "verification_feedback": (
                "Calculated financial ratios are missing. Rerun calculations."
            ),
            "logs": logs,
        }

    # 3. Check for specific ratio calculation anomalies
    # If Net Income is positive, ROE and Net Profit Margin must also be positive.
    net_income = financials.get("net_income", 0.0)
    equity = financials.get("shareholder_equity", 0.0)
    revenue = financials.get("revenue", 0.0)

    if net_income > 0:
        if equity > 0 and ratios.get("return_on_equity", 0.0) <= 0:
            logs.append("Verification Failed: ROE calculation anomaly detected.")
            return {
                "is_verified": False,
                "verification_feedback": (
                    "Return on Equity (ROE) calculation anomaly: Net Income is "
                    "positive, but ROE is non-positive. Re-calculate."
                ),
                "logs": logs,
            }
        if revenue > 0 and ratios.get("net_profit_margin", 0.0) <= 0:
            logs.append(
                "Verification Failed: Net Profit Margin calculation anomaly detected."
            )
            return {
                "is_verified": False,
                "verification_feedback": (
                    "Net Profit Margin anomaly: Net Income is positive, but Net "
                    "Profit Margin is non-positive. Re-calculate."
                ),
                "logs": logs,
            }

    # 4. Check if final report markdown matches expectations
    if not report or len(report.strip()) < 500:
        logs.append("Verification Failed: Report is missing or too brief.")
        return {
            "is_verified": False,
            "verification_feedback": (
                "Final report is too brief or empty. Regenerate summary."
            ),
            "logs": logs,
        }

    logs.append("Verification Passed: Calculations and report are verified.")
    return {
        "is_verified": True,
        "verification_feedback": "",
        "logs": logs,
    }


async def report_node(state: AgentState) -> dict:
    """
    Saves the final verified report and marks the graph execution complete.
    """
    doc_id = state.get("document_id")
    report_md = state.get("final_report")
    logs = state.get("logs", [])

    if not doc_id:
        logs.append("Error: document_id is missing from state.")
        return {"logs": logs}
    if not report_md:
        logs.append("Error: final_report is missing from state.")
        return {"logs": logs}

    logs.append("Saving final verified report to database...")

    async with SessionLocal() as db:
        await create_analysis_report(db, uuid.UUID(doc_id), report_md)
        await update_document_status(db, uuid.UUID(doc_id), "complete")

    logs.append("Report saved successfully. Analysis complete.")

    return {
        "logs": logs,
        "messages": [
            AIMessage(
                content="Financial analysis report finalized and saved successfully."
            )
        ],
    }
