from unittest.mock import AsyncMock, patch

import pytest

from app.agent.tools import calculate_ratios_tool


@pytest.mark.asyncio
async def test_calculate_ratios_tool_success():
    # Mock data with typical values
    mock_financials = {
        "revenue": 1000.0,
        "operating_income": 200.0,
        "net_income": 150.0,
        "total_assets": 5000.0,
        "total_liabilities": 2000.0,
        "shareholder_equity": 3000.0,
        "total_debt": 1000.0,
        "current_assets": 800.0,
        "current_liabilities": 400.0,
        "operating_cash_flow": 120.0,
    }

    # Mock database writes during test.
    mock_db_session = AsyncMock()
    mock_context_manager = AsyncMock()
    mock_context_manager.__aenter__ = AsyncMock(return_value=mock_db_session)
    mock_context_manager.__aexit__ = AsyncMock(return_value=False)
    with (
        patch("app.agent.tools.SessionLocal", return_value=mock_context_manager),
        patch(
            "app.agent.tools.create_financial_ratio", new_callable=AsyncMock
        ) as mock_create_ratio,
    ):
        ratios = await calculate_ratios_tool(
            document_id="00000000-0000-0000-0000-000000000000",
            financials=mock_financials,
        )

        # Current Ratio: 800 / 400 = 2.0
        assert ratios["current_ratio"] == 2.0

        # Return on Equity: 150 / 3000 = 0.05 (5.0%)
        assert ratios["return_on_equity"] == 0.05

        # Debt to Equity: 1000 / 3000 = 0.3333
        assert ratios["debt_to_equity"] == 0.3333

        # Net Profit Margin: 150 / 1000 = 0.15 (15.0%)
        assert ratios["net_profit_margin"] == 0.15

        # Verify that ratios were saved to the database 4 times
        assert mock_create_ratio.call_count == 4


@pytest.mark.asyncio
async def test_calculate_ratios_tool_zero_division():
    # Mock data where denominators are zero to test division safety
    mock_financials = {
        "revenue": 0.0,
        "net_income": 150.0,
        "shareholder_equity": 0.0,
        "current_assets": 800.0,
        "current_liabilities": 0.0,
    }

    mock_db_session = AsyncMock()
    mock_context_manager = AsyncMock()
    mock_context_manager.__aenter__ = AsyncMock(return_value=mock_db_session)
    mock_context_manager.__aexit__ = AsyncMock(return_value=False)
    with (
        patch("app.agent.tools.SessionLocal", return_value=mock_context_manager),
        patch(
            "app.agent.tools.create_financial_ratio", new_callable=AsyncMock
        ) as mock_create_ratio,
    ):
        ratios = await calculate_ratios_tool(
            document_id="00000000-0000-0000-0000-000000000000",
            financials=mock_financials,
        )

        # All division operations should fallback to 0.0 without crashing
        assert ratios["current_ratio"] == 0.0
        assert ratios["return_on_equity"] == 0.0
        assert ratios["debt_to_equity"] == 0.0
        assert ratios["net_profit_margin"] == 0.0
        assert mock_create_ratio.call_count == 4
