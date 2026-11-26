import { Link } from "react-router-dom";
import { useDashboardSummary } from "../../hooks/useDashboardSummary";
import CategorySpendingChart from "../../components/dashboard/CategorySpendingChart";
import DashboardHeader from "../../components/dashboard/DashboardHeader";
import MonthlyExpenseChart from "../../components/dashboard/MonthlyExpenseChart";
import RecentExpensesTable from "../../components/dashboard/RecentExpensesTable";
import SummaryCard from "../../components/dashboard/SummaryCard";

const formatRecordedAmount = (value: number | string | null, currencyCode?: string | null): string => {
  if (value === null) return "Not totaled";
  const amount = Number(value);
  return Number.isFinite(amount) ? `${amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${currencyCode ?? ""}`.trim() : "—";
};

function Dashboard() {
  const { data, isLoading, isError, refetch, isFetching } = useDashboardSummary();

  if (isLoading) {
    return <div className="space-y-7" aria-live="polite" aria-label="Loading dashboard">
      <div className="h-28 animate-pulse rounded-2xl bg-slate-200" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{Array.from({ length: 4 }, (_, index) => <div key={index} className="h-28 animate-pulse rounded-2xl bg-white shadow-sm" />)}</div>
      <div className="grid gap-5 xl:grid-cols-2">{Array.from({ length: 2 }, (_, index) => <div key={index} className="h-80 animate-pulse rounded-2xl bg-white shadow-sm" />)}</div>
    </div>;
  }

  if (isError || !data) {
    return <section role="alert" className="rounded-2xl border border-red-200 bg-white p-7 shadow-sm">
      <h1 className="text-xl font-semibold text-slate-950">Dashboard could not load</h1>
      <p className="mt-2 text-sm text-slate-600">We couldn’t fetch your expense summary. Your records are unchanged.</p>
      <button type="button" onClick={() => void refetch()} disabled={isFetching} className="mt-5 rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">{isFetching ? "Trying again…" : "Try again"}</button>
    </section>;
  }

  return (
    <div className="space-y-7">
      <DashboardHeader />
      <div role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-950">
        Totals and charts are separated by confirmed currency. Unknown historical amounts are never included in a currency total.
      </div>
      <section aria-label="Expense summary" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryCard title="Total recorded amount" value={data.total_expenses === null ? "See currency breakdown" : formatRecordedAmount(data.total_expenses)} subtitle="Only available when records use one confirmed currency" />
        <SummaryCard title="This month" value={data.current_month_expenses === null ? "See currency breakdown" : formatRecordedAmount(data.current_month_expenses)} subtitle="Only available when records use one confirmed currency" />
        <SummaryCard title="Expense count" value={data.expense_count.toLocaleString()} subtitle="Active records" />
        <SummaryCard title="Transactions this month" value={data.current_month_count.toLocaleString()} subtitle="Based on expense date" />
      </section>
      {data.totals_by_currency.length > 0 && <section aria-label="Expense totals by currency" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{data.totals_by_currency.map((total) => {
        const current = data.current_month_totals_by_currency.find((item) => item.currency_code === total.currency_code);
        const label = total.currency_code ?? "Unknown currency";
        return <SummaryCard key={label} title={`${label} recorded amount`} value={formatRecordedAmount(total.amount, total.currency_code)} subtitle={`${total.expense_count} expenses · this month ${formatRecordedAmount(current?.amount ?? (current ? null : "0"), total.currency_code)}`} />;
      })}</section>}
      {data.expense_count === 0 && <section className="rounded-2xl border border-blue-200 bg-blue-50 p-6 sm:p-8"><p className="text-sm font-semibold uppercase tracking-wide text-blue-800">Your workspace is ready</p><h2 className="mt-2 text-xl font-semibold text-slate-950">Start with your first expense</h2><p className="mt-2 max-w-xl text-sm leading-6 text-slate-700">Add a business expense to see it here. You can update or soft-delete it later.</p><Link to="/expenses/new" className="mt-5 inline-flex rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800">Add your first expense</Link></section>}
      <section aria-label="Spending charts" className="grid gap-5 xl:grid-cols-2">
        <MonthlyExpenseChart points={data.monthly_totals} />
        <CategorySpendingChart points={data.category_totals} />
      </section>
      <section className="flex flex-col gap-3 rounded-2xl border border-blue-200 bg-blue-50 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div><h2 className="font-semibold text-slate-950">Explore your spending in more detail</h2><p className="mt-1 text-sm text-slate-700">Filter periods, compare merchants and categories, and export your recorded expenses.</p></div>
        <Link to="/reports" className="inline-flex min-h-10 shrink-0 items-center justify-center rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Open reports</Link>
      </section>
      <RecentExpensesTable expenses={data.recent_expenses} />
      {data.top_merchants.length > 0 && <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><h2 className="text-base font-semibold text-slate-900">Top merchants by recorded amount</h2><ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{data.top_merchants.map((merchant) => <li key={`${merchant.currency_code ?? "unknown"}-${merchant.label}`} className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 px-4 py-3"><span className="truncate text-sm font-medium text-slate-700">{merchant.label} <span className="text-xs text-slate-500">{merchant.currency_code ?? "Unknown currency"}</span></span><span className="shrink-0 text-sm font-semibold tabular-nums text-slate-900">{formatRecordedAmount(merchant.amount, merchant.currency_code)}</span></li>)}</ul></section>}
    </div>
  );
}

export default Dashboard;
