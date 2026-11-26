import { useMemo, useState } from "react";
import { toast } from "react-hot-toast";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download, FileSpreadsheet, FileText, Search } from "lucide-react";
import { downloadReport, type ReportFilters } from "../../api/reports";
import { useReports } from "../../hooks/useReports";

const COLORS = ["#2563eb", "#7c3aed", "#0891b2", "#ea580c", "#16a34a", "#db2777", "#ca8a04", "#4f46e5"];
const PERIODS: { value: ReportFilters["period"]; label: string }[] = [
  { value: "this_month", label: "This month" }, { value: "last_month", label: "Last month" },
  { value: "last_3_months", label: "Last 3 months" }, { value: "last_6_months", label: "Last 6 months" },
  { value: "this_year", label: "This year" }, { value: "last_year", label: "Last year" }, { value: "custom", label: "Custom range" },
];
const amount = (value: string | number | null | undefined) => value == null ? "—" : new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value));
const percent = (value: string | null) => value == null ? "No comparison baseline" : `${Number(value) > 0 ? "+" : ""}${Number(value).toFixed(1)}%`;

function Reports() {
  const [period, setPeriod] = useState<ReportFilters["period"]>("this_month");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [category, setCategory] = useState("");
  const [merchant, setMerchant] = useState("");
  const [search, setSearch] = useState("");
  const [merchantLimit, setMerchantLimit] = useState(5);
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState<NonNullable<ReportFilters["sort_by"]>>("expense_date");
  const [direction, setDirection] = useState<NonNullable<ReportFilters["direction"]>>("desc");
  const [exporting, setExporting] = useState(false);
  const customReady = period !== "custom" || Boolean(startDate && endDate);
  const filters = useMemo<ReportFilters>(() => ({
    period,
    ...(period === "custom" ? { start_date: startDate, end_date: endDate } : {}),
    ...(category ? { category } : {}), ...(merchant.trim() ? { merchant: merchant.trim() } : {}),
    ...(search.trim() ? { search: search.trim() } : {}), page, page_size: 20, sort_by: sortBy, direction,
  }), [period, startDate, endDate, category, merchant, search, page, sortBy, direction]);
  const reports = useReports(filters, merchantLimit, customReady);
  const reportError = reports.overview.error || reports.categories.error || reports.merchants.error || reports.trends.error || reports.expenses.error || reports.tax.error;
  const overview = reports.overview.data;
  const categoryData = reports.categories.data;
  const merchantData = reports.merchants.data;
  const trendData = reports.trends.data;
  const expenseData = reports.expenses.data;
  const tax = reports.tax.data;
  const pending = customReady && (reports.overview.isLoading || reports.categories.isLoading || reports.expenses.isLoading);
  const singleCurrency = overview?.currency_status === "configured" ? overview.currency_code : null;
  const categoryChart = categoryData?.categories.filter((row) => row.currency_code === singleCurrency && row.total_amount !== null).map((row) => ({ name: row.category, value: Number(row.total_amount) })) ?? [];
  const merchantChart = merchantData?.merchants.filter((row) => row.currency_code === singleCurrency && row.total_amount !== null).map((row) => ({ name: row.merchant, value: Number(row.total_amount) })) ?? [];
  const trendChart = trendData?.points.filter((point) => point.currency_code === singleCurrency && point.total_amount !== null).map((point) => ({ name: point.label, value: Number(point.total_amount) })) ?? [];

  async function exportFile(format: "csv" | "pdf", kind: "expenses" | "categories" | "merchants" = "expenses") {
    setExporting(true);
    try { await downloadReport(format, filters, kind); toast.success(`${format.toUpperCase()} report downloaded`); }
    catch { toast.error("Report export failed. Try again."); }
    finally { setExporting(false); }
  }

  return (
    <main className="mx-auto max-w-7xl space-y-6 pb-10">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div><p className="text-sm font-medium text-blue-700">Financial intelligence</p><h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">Reports</h1><p className="mt-2 text-sm text-slate-600">Explore recorded expenses and prepare organized summaries.</p></div>
        <div className="flex flex-wrap gap-2">
          <button type="button" disabled={exporting || !customReady} onClick={() => void exportFile("csv")} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"><FileSpreadsheet size={16} />Export CSV</button>
          <button type="button" disabled={exporting || !customReady} onClick={() => void exportFile("pdf")} className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-3 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-50"><FileText size={16} />Export PDF</button>
        </div>
      </header>

      <section aria-label="Report filters" className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <label className="text-xs font-medium text-slate-600">Period<select value={period} onChange={(event) => { setPeriod(event.target.value as ReportFilters["period"]); setPage(1); }} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 focus-visible:outline-2 focus-visible:outline-blue-600">{PERIODS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
          {period === "custom" && <><label className="text-xs font-medium text-slate-600">Start date<input aria-label="Start date" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm" /></label><label className="text-xs font-medium text-slate-600">End date<input aria-label="End date" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm" /></label></>}
          <label className="text-xs font-medium text-slate-600">Category<select value={category} onChange={(event) => { setCategory(event.target.value); setPage(1); }} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm"><option value="">All categories</option>{reports.categoryOptions.data?.categories.map((row) => <option key={row.category} value={row.category}>{row.category}</option>)}</select></label>
          <label className="text-xs font-medium text-slate-600">Merchant<input value={merchant} onChange={(event) => { setMerchant(event.target.value); setPage(1); }} placeholder="Filter merchant" className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm" /></label>
          <label className="text-xs font-medium text-slate-600">Search expenses<span className="relative mt-1 block"><Search aria-hidden="true" size={16} className="absolute left-3 top-3 text-slate-400" /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Merchant, notes, category" className="w-full rounded-lg border border-slate-300 py-2.5 pl-9 pr-3 text-sm" /></span></label>
        </div>
        {period === "custom" && !customReady && <p className="mt-3 text-sm text-amber-800" role="status">Choose both dates to load a custom report.</p>}
        {period === "custom" && customReady && startDate > endDate && <p className="mt-3 text-sm text-red-700" role="alert">Start date must be on or before end date.</p>}
      </section>

      <aside role="note" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-950">
        {overview?.currency_note ?? "Amounts are grouped by confirmed currency. Unknown historical currency remains separate; no conversion is applied."}
      </aside>
      {reportError && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">Could not load reports. Review the selected dates and try again.</div>}
      {!customReady ? null : pending ? <div role="status" className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">Loading report data…</div> : !reportError && overview && (
        <>
          <section aria-label="Financial overview" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[["Period total", amount(overview.total_amount)], ["Expenses", overview.expense_count.toLocaleString()], ["Average expense", amount(overview.average_amount)], ["Highest / lowest", `${amount(overview.highest_amount)} / ${amount(overview.lowest_amount)}`], ["Distinct merchants", overview.distinct_merchants], ["Categories", overview.distinct_categories], ["Change vs previous period", amount(overview.change_amount)], ["Change percentage", percent(overview.change_percent)]].map(([label, value]) => <article key={label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p><p className="mt-2 text-xl font-semibold tabular-nums text-slate-950">{value}</p></article>)}
          </section>
          <section aria-label="Totals by confirmed currency" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{overview.totals_by_currency.map((total) => <article key={total.currency_code ?? "unknown"} className="rounded-xl border border-blue-200 bg-blue-50 p-4"><h2 className="text-sm font-semibold text-blue-950">{total.currency_code ?? "Unknown currency"}</h2><p className="mt-2 text-xl font-semibold tabular-nums">{total.amount === null ? "Not totaled" : `${amount(total.amount)} ${total.currency_code}`}</p><p className="mt-1 text-xs text-slate-600">{total.expense_count} expenses</p></article>)}</section>
          <section className="grid gap-5 xl:grid-cols-2">
            <article className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold text-slate-900">Spending trend</h2><p className="mt-1 text-xs text-slate-500">{trendData?.granularity ?? "period"} totals · comparison is against the preceding date range.</p>{trendChart.length ? <div className="mt-4 h-64" role="img" aria-label="Spending trend chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={trendChart}><CartesianGrid stroke="#e2e8f0" strokeDasharray="4 4" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 10 }} minTickGap={24} /><YAxis tick={{ fontSize: 10 }} /><Tooltip formatter={(value) => [amount(Number(value)), "Stored amount"]} /><Line dataKey="value" stroke="#2563eb" strokeWidth={3} dot={false} /></LineChart></ResponsiveContainer></div> : <Empty>No expenses in this period.</Empty>}</article>
            <article className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold text-slate-900">Category spending</h2><p className="mt-1 text-xs text-slate-500">Includes uncategorized records where available.</p>{categoryChart.length ? <div className="mt-4 grid gap-2 md:grid-cols-2"><div className="h-64" role="img" aria-label="Category spending donut chart"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={categoryChart} dataKey="value" nameKey="name" innerRadius={55} outerRadius={92} paddingAngle={2}>{categoryChart.map((item, index) => <Cell key={item.name} fill={COLORS[index % COLORS.length]} />)}</Pie><Tooltip formatter={(value) => [amount(Number(value)), "Stored amount"]} /><Legend /></PieChart></ResponsiveContainer></div><div className="h-64" role="img" aria-label="Category comparison bar chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={categoryChart} layout="vertical" margin={{ left: 8, right: 10 }}><CartesianGrid stroke="#e2e8f0" horizontal={false} /><XAxis type="number" tick={{ fontSize: 10 }} /><YAxis dataKey="name" type="category" width={100} tick={{ fontSize: 10 }} /><Tooltip formatter={(value) => [amount(Number(value)), "Stored amount"]} /><Bar dataKey="value" fill="#4f46e5" radius={[0, 5, 5, 0]} /></BarChart></ResponsiveContainer></div></div> : <Empty>No category data for this period.</Empty>}</article>
            <article className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex flex-wrap items-center justify-between gap-2"><div><h2 className="font-semibold text-slate-900">Merchant spending</h2><p className="mt-1 text-xs text-slate-500">Uses reviewed normalized names when present.</p></div><label className="text-xs text-slate-600">Display<select aria-label="Merchant result count" value={merchantLimit} onChange={(event) => setMerchantLimit(Number(event.target.value))} className="ml-2 rounded-lg border border-slate-300 px-2 py-1.5"><option value={5}>Top 5</option><option value={10}>Top 10</option><option value={0}>All</option></select></label></div>{merchantChart.length ? <div className="mt-4 h-64" role="img" aria-label="Merchant spending comparison chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={merchantChart} layout="vertical" margin={{ left: 8, right: 10 }}><CartesianGrid stroke="#e2e8f0" horizontal={false} /><XAxis type="number" tick={{ fontSize: 10 }} /><YAxis dataKey="name" type="category" width={110} tick={{ fontSize: 10 }} /><Tooltip formatter={(value) => [amount(Number(value)), "Stored amount"]} /><Bar dataKey="value" fill="#0891b2" radius={[0, 5, 5, 0]} /></BarChart></ResponsiveContainer></div> : <Empty>No merchant data for this period.</Empty>}</article>
          <article className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="font-semibold text-slate-900">Tax-preparation summary</h2><p className="mt-1 text-xs text-slate-500">Organization only. This is not a tax return or tax advice.</p>{tax ? <dl className="mt-4 grid grid-cols-2 gap-4 text-sm"><Metric label="Recorded amount" value={amount(tax.total_amount)} /><Metric label="Expenses without receipt" value={tax.expenses_without_receipt} /><Metric label="Receipt available" value={tax.receipt_count} /><Metric label="Uncategorized" value={tax.uncategorized_count} /><Metric label="Review recommended" value={tax.manual_review_count} /><Metric label="Missing key information" value={tax.missing_information_count} /></dl> : <Empty>Tax summary is unavailable.</Empty>}<p className="mt-4 text-xs leading-5 text-slate-500">No tax rates, deductibility rules, or jurisdiction assumptions are applied.</p></article>
            <details className="xl:col-span-2 rounded-xl border border-slate-200 p-4 text-sm text-slate-700">
              <summary className="w-fit cursor-pointer rounded font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600">View chart data</summary>
              <div className="mt-4 grid gap-5 md:grid-cols-3">
                <table className="w-full text-left"><caption className="mb-2 text-left font-semibold">Spending trend</caption><thead><tr><th scope="col" className="py-1">Period</th><th scope="col" className="py-1 text-right">Stored amount</th></tr></thead><tbody>{trendChart.map((row) => <tr key={row.name}><th scope="row" className="py-1 font-normal">{row.name}</th><td className="py-1 text-right tabular-nums">{amount(row.value)}</td></tr>)}</tbody></table>
                <table className="w-full text-left"><caption className="mb-2 text-left font-semibold">Category spending</caption><thead><tr><th scope="col" className="py-1">Category</th><th scope="col" className="py-1 text-right">Stored amount</th></tr></thead><tbody>{categoryChart.map((row) => <tr key={row.name}><th scope="row" className="py-1 font-normal">{row.name}</th><td className="py-1 text-right tabular-nums">{amount(row.value)}</td></tr>)}</tbody></table>
                <table className="w-full text-left"><caption className="mb-2 text-left font-semibold">Merchant spending</caption><thead><tr><th scope="col" className="py-1">Merchant</th><th scope="col" className="py-1 text-right">Stored amount</th></tr></thead><tbody>{merchantChart.map((row) => <tr key={row.name}><th scope="row" className="py-1 font-normal">{row.name}</th><td className="py-1 text-right tabular-nums">{amount(row.value)}</td></tr>)}</tbody></table>
              </div>
            </details>
          </section>
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="flex flex-col gap-3 border-b border-slate-200 p-5 sm:flex-row sm:items-center sm:justify-between"><div><h2 className="font-semibold text-slate-900">Expense details</h2><p className="mt-1 text-xs text-slate-500">{expenseData?.total ?? 0} matching records · subtotal {amount(expenseData?.total_amount)}</p></div><div className="flex items-center gap-2"><label className="text-xs text-slate-600">Sort by<select value={sortBy} onChange={(event) => setSortBy(event.target.value as NonNullable<ReportFilters["sort_by"]>)} className="ml-2 rounded-lg border border-slate-300 px-2 py-1.5"><option value="expense_date">Date</option><option value="merchant">Merchant</option><option value="category">Category</option><option value="amount">Amount</option></select></label><button type="button" aria-label="Toggle sort direction" onClick={() => setDirection(direction === "asc" ? "desc" : "asc")} className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm">{direction === "asc" ? "Ascending" : "Descending"}</button></div></div>
            <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Date</th><th className="px-4 py-3">Merchant</th><th className="px-4 py-3">Description</th><th className="px-4 py-3">Category</th><th className="px-4 py-3 text-right">Amount</th><th className="px-4 py-3">Receipt / review</th></tr></thead><tbody className="divide-y divide-slate-100">{expenseData?.expenses.map((item, index) => <tr key={`${item.expense_date}-${item.merchant}-${index}`}><td className="whitespace-nowrap px-4 py-3 text-slate-600">{item.expense_date}</td><td className="px-4 py-3 font-medium text-slate-900">{item.normalized_merchant ?? item.merchant}</td><td className="max-w-64 truncate px-4 py-3 text-slate-600" title={item.description ?? ""}>{item.description || "—"}</td><td className="px-4 py-3 text-slate-600">{item.category}</td><td className="px-4 py-3 text-right tabular-nums text-slate-900">{amount(item.amount)} <span className="text-xs text-slate-500">{item.currency_code ?? "Unknown currency"}</span></td><td className="px-4 py-3 text-xs text-slate-600">{item.receipt_available ? "Receipt" : "No receipt"}{item.review_recommended ? " · Review" : ""}</td></tr>)}</tbody></table>{(!expenseData?.expenses.length && !reports.expenses.isLoading) && <Empty>No expenses match these filters.</Empty>}</div>
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-sm"><span className="text-slate-600">Page {page} of {Math.max(1, Math.ceil((expenseData?.total ?? 0) / 20))}</span><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)} className="rounded-lg border border-slate-300 px-3 py-1.5 disabled:opacity-40">Previous</button><button type="button" disabled={page * 20 >= (expenseData?.total ?? 0)} onClick={() => setPage((value) => value + 1)} className="rounded-lg border border-slate-300 px-3 py-1.5 disabled:opacity-40">Next</button></div></div>
          </section>
          <div className="flex flex-wrap justify-end gap-2"><button type="button" disabled={exporting} onClick={() => void exportFile("csv", "categories")} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 disabled:opacity-50"><Download size={15} />Category CSV</button><button type="button" disabled={exporting} onClick={() => void exportFile("csv", "merchants")} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-700 disabled:opacity-50"><Download size={15} />Merchant CSV</button></div>
        </>
      )}
    </main>
  );
}

function Empty({ children }: { children: string }) { return <div className="grid min-h-28 place-items-center rounded-xl bg-slate-50 p-4 text-center text-sm text-slate-500">{children}</div>; }
function Metric({ label, value }: { label: string; value: string | number }) { return <div className="rounded-xl bg-slate-50 p-3"><dt className="text-xs text-slate-500">{label}</dt><dd className="mt-1 font-semibold tabular-nums text-slate-900">{value}</dd></div>; }

export default Reports;
