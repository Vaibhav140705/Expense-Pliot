import csv
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.reports import CategoryReport, ExpenseReportPage, MerchantReport, ReportOverview, TaxSummary, TrendReport
from app.services.reporting_service import ReportingService, ReportQuery, resolve_period

router = APIRouter(prefix="/reports", tags=["Reports"])


async def report_query(
    period: Literal["this_month", "last_month", "last_3_months", "last_6_months", "this_year", "last_year", "custom"] = Query("this_month"),
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = Query(None, max_length=100),
    merchant: str | None = Query(None, max_length=255),
    search: str | None = Query(None, max_length=255),
    page: int = Query(1, ge=1, le=1000000),
    page_size: int = Query(25, ge=1, le=100),
    sort_by: Literal["expense_date", "merchant", "category", "amount"] = "expense_date",
    direction: Literal["asc", "desc"] = "desc",
) -> ReportQuery:
    try:
        low, high = resolve_period(period, start_date, end_date)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return ReportQuery(period=period, start_date=low, end_date=high,
        category=category.strip() if category and category.strip() else None,
        merchant=merchant.strip() if merchant and merchant.strip() else None,
        search=search.strip() if search and search.strip() else None,
        page=page, page_size=page_size, sort_by=sort_by, direction=direction)


@router.get("/overview", response_model=ReportOverview)
async def overview(query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ReportingService.overview(db, user, query)


@router.get("/categories", response_model=CategoryReport)
async def categories(query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ReportingService.categories(db, user, query)


@router.get("/merchants", response_model=MerchantReport, responses={422: {"description": "Invalid report filters"}})
async def merchants(
    limit: int = Query(5, ge=0, le=10, description="5, 10, or 0 for the full breakdown"),
    query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if limit not in {0, 5, 10}:
        raise HTTPException(status_code=422, detail="limit must be 5, 10, or 0 for all merchants.")
    return await ReportingService.merchants(db, user, query, limit)


@router.get("/trends", response_model=TrendReport)
async def trends(query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ReportingService.trends(db, user, query)


@router.get("/expenses", response_model=ExpenseReportPage)
async def expenses(query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ReportingService.expenses(db, user, query)


@router.get("/tax-summary", response_model=TaxSummary)
async def tax_summary(query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await ReportingService.tax_summary(db, user, query)


def _safe_csv_cell(value):
    if not isinstance(value, str):
        return value
    candidate = value.lstrip(" \t\r\n")
    if candidate.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@router.get("/export/csv")
async def export_csv(
    kind: Literal["expenses", "categories", "merchants"] = "expenses",
    query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    async def content():
        buffer = io.StringIO(newline="")
        first = True
        async for row in awaitable_rows():
            writer = csv.writer(buffer, lineterminator="\r\n")
            writer.writerow([_safe_csv_cell(value) for value in row])
            encoded = buffer.getvalue().encode("utf-8")
            yield (b"\xef\xbb\xbf" if first else b"") + encoded
            first = False
            buffer.seek(0)
            buffer.truncate(0)

    async def awaitable_rows():
        async for row in ReportingService.csv_rows(db, user, query, kind):
            yield row

    filename = f"expensepilot-{kind}-{query.start_date.isoformat()}-{query.end_date.isoformat()}.csv"
    return StreamingResponse(content(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "private, no-store"})


def _pdf_text(value: str) -> str:
    safe = value.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").replace("\r", " ").replace("\n", " ")


def _pdf_document(lines: list[str]) -> bytes:
    wrapped: list[str] = []
    for line in lines:
        if not line:
            wrapped.append("")
        else:
            wrapped.extend(line[i:i + 100] for i in range(0, len(line), 100))
    page_lines = [wrapped[i:i + 46] for i in range(0, len(wrapped), 46)] or [[]]
    objects: list[bytes] = []
    page_ids = [4 + i * 2 for i in range(len(page_lines))]
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_lines)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for index, page in enumerate(page_lines):
        page_id = 4 + index * 2
        content_id = page_id + 1
        commands = ["BT", "/F1 9 Tf", "48 754 Td", "13 TL"]
        for line in page:
            commands += [f"({_pdf_text(line)}) Tj", "T*"]
        commands += [f"({index + 1} / {len(page_lines)}) Tj", "ET"]
        stream = "\n".join(commands).encode("latin-1", errors="replace")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode())
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    output = bytearray(b"%PDF-1.4\n% ExpensePilot report\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(output)


@router.get("/export/pdf")
async def export_pdf(query: ReportQuery = Depends(report_query), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    overview_data = await ReportingService.overview(db, user, query)
    category_data = await ReportingService.categories(db, user, query)
    merchant_data = await ReportingService.merchants(db, user, query, 10)
    trend_data = await ReportingService.trends(db, user, query)
    expenses_data = await ReportingService.expenses(db, user, ReportQuery(**{**query.__dict__, "page": 1, "page_size": 200}))
    lines = [
        "ExpensePilot | Financial report", f"Period: {query.start_date.isoformat()} to {query.end_date.isoformat()} ({query.period})",
        f"Generated: {date.today().isoformat()}", "", "FINANCIAL OVERVIEW",
        "Amounts by confirmed currency:",
        *[f"{item.currency_code or 'Unknown currency'}: {item.amount if item.amount is not None else 'Not totaled'} ({item.expense_count} expenses)" for item in overview_data.totals_by_currency],
        f"Single-currency total: {overview_data.total_amount if overview_data.total_amount is not None else 'Not available for mixed or unknown currency records'}", f"Recorded expenses: {overview_data.expense_count}",
        f"Average: {overview_data.average_amount if overview_data.average_amount is not None else 'N/A'}",
        f"Highest: {overview_data.highest_amount if overview_data.highest_amount is not None else 'N/A'} | Lowest: {overview_data.lowest_amount if overview_data.lowest_amount is not None else 'N/A'}",
        f"Previous period amount: {overview_data.previous_total} | Change: {overview_data.change_amount} | Change percent: {overview_data.change_percent if overview_data.change_percent is not None else 'N/A'}",
        "Unknown-currency values are not summed. No currency conversion is applied.", "", "CATEGORY BREAKDOWN",
    ]
    lines.extend(f"{row.category} ({row.currency_code or 'Unknown currency'}): {row.total_amount if row.total_amount is not None else 'Not totaled'} | {row.expense_count} expenses | {row.percentage if row.percentage is not None else 'N/A'}%" for row in category_data.categories)
    lines += ["", "TOP MERCHANTS"]
    lines.extend(f"{row.merchant} ({row.currency_code or 'Unknown currency'}): {row.total_amount if row.total_amount is not None else 'Not totaled'} | {row.transaction_count} transactions" for row in merchant_data.merchants)
    lines += ["", f"TREND ({trend_data.granularity})"]
    lines.extend(f"{point.label} ({point.currency_code or 'Unknown currency'}): {point.total_amount if point.total_amount is not None else 'Not totaled'} ({point.expense_count})" for point in trend_data.points)
    lines += ["", "DETAIL (first 200 matching expenses)", "Date | Merchant | Category | Amount | Currency | Receipt | Review"]
    lines.extend(f"{row.expense_date.isoformat()} | {row.merchant} | {row.category} | {row.amount} | {row.currency_code or 'Unknown currency'} | {'Yes' if row.receipt_available else 'No'} | {'Yes' if row.review_recommended else 'No'}" for row in expenses_data.expenses)
    if expenses_data.total > len(expenses_data.expenses):
        lines.append(f"Showing 200 of {expenses_data.total} rows; use CSV export for the complete result.")
    lines += ["", "BOOKKEEPING / TAX PREPARATION NOTE", "This organizational summary is not a tax return or tax advice. No jurisdiction-specific tax rules, deductibility, or tax calculations are applied."]
    filename = f"expensepilot-report-{query.start_date.isoformat()}-{query.end_date.isoformat()}.pdf"
    return StreamingResponse(iter([_pdf_document(lines)]), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "private, no-store"})
