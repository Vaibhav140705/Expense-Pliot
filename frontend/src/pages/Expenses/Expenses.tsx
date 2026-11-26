import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { Plus, Search, SlidersHorizontal } from "lucide-react";
import { useExpenses } from "../../hooks/useExpenses";
import { useDeleteExpense } from "../../hooks/useExpenseMutations";
import type { ExpenseFilters } from "../../api/expense";
import type { Expense } from "../../types/expense";
import { formatDate } from "../../utils/date";
import { getApiErrorMessage } from "../../utils/apiError";

const pageSize = 20;
const formatAmount = (value: number | string) => Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function Expenses() {
  const [draftSearch, setDraftSearch] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [merchant, setMerchant] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [orderBy, setOrderBy] = useState<ExpenseFilters["order_by"]>("expense_date");
  const [direction, setDirection] = useState<"asc" | "desc">("desc");
  const [offset, setOffset] = useState(0);
  const deleteMutation = useDeleteExpense();
  const filters = useMemo<ExpenseFilters>(() => ({
    q: search || undefined,
    category: category.trim() || undefined,
    merchant: merchant.trim() || undefined,
    date_from: dateFrom && dateTo && dateFrom > dateTo ? undefined : (dateFrom || undefined),
    date_to: dateFrom && dateTo && dateFrom > dateTo ? undefined : (dateTo || undefined),
    order_by: orderBy,
    direction,
    limit: pageSize,
    offset,
  }), [search, category, merchant, dateFrom, dateTo, orderBy, direction, offset]);
  const expensesQuery = useExpenses(filters);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      setSearch(draftSearch.trim());
      setOffset(0);
    }, 250);
    return () => window.clearTimeout(timeout);
  }, [draftSearch]);

  const resetPage = (update: () => void) => {
    update();
    setOffset(0);
  };

  const removeExpense = async (expense: Expense) => {
    if (!window.confirm(`Move the expense from ${expense.merchant} to deleted records?`)) return;
    try {
      await deleteMutation.mutateAsync(expense.id);
      toast.success("Expense moved to deleted records.");
    } catch (error) {
      toast.error(getApiErrorMessage(error, "Could not delete this expense. Please try again."));
    }
  };

  const page = expensesQuery.data;
  const totalPages = page ? Math.max(1, Math.ceil(page.total / pageSize)) : 1;
  const currentPage = Math.floor(offset / pageSize) + 1;

  return (
    <div className="space-y-6">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div><p className="text-sm font-semibold text-blue-700">Business records</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">Expenses</h1><p className="mt-2 text-sm text-slate-600">Search, review, and update your expense records.</p></div>
        <Link to="/expenses/new" className="inline-flex min-h-11 items-center justify-center gap-2 self-start rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800"><Plus size={18} aria-hidden="true" />Add expense</Link>
      </header>

      <section aria-label="Expense filters" className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
        <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-800"><SlidersHorizontal size={17} aria-hidden="true" />Find records</div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="relative sm:col-span-2 xl:col-span-1"><label htmlFor="expense-search" className="sr-only">Search merchant, category or notes</label><Search size={17} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input id="expense-search" type="search" value={draftSearch} onChange={(event) => setDraftSearch(event.target.value)} placeholder="Search expenses" className="min-h-11 w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" /></div>
          <div><label htmlFor="expense-category-filter" className="sr-only">Filter by category</label><input id="expense-category-filter" value={category} onChange={(event) => resetPage(() => setCategory(event.target.value))} placeholder="Category (exact)" className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" /></div>
          <div><label htmlFor="expense-merchant-filter" className="sr-only">Filter by merchant</label><input id="expense-merchant-filter" value={merchant} onChange={(event) => resetPage(() => setMerchant(event.target.value))} placeholder="Merchant contains…" className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" /></div>
          <div><label htmlFor="expense-sort" className="sr-only">Sort expenses</label><select id="expense-sort" value={orderBy} onChange={(event) => resetPage(() => setOrderBy(event.target.value as ExpenseFilters["order_by"]))} className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10"><option value="expense_date">Sort: expense date</option><option value="created_at">Sort: created date</option><option value="amount">Sort: amount</option><option value="merchant">Sort: merchant</option><option value="category">Sort: category</option></select></div>
          <div><label htmlFor="expense-from" className="mb-1 block text-xs font-medium text-slate-600">From date</label><input id="expense-from" type="date" value={dateFrom} onChange={(event) => resetPage(() => setDateFrom(event.target.value))} className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" /></div>
          <div><label htmlFor="expense-to" className="mb-1 block text-xs font-medium text-slate-600">To date</label><input id="expense-to" type="date" value={dateTo} onChange={(event) => resetPage(() => setDateTo(event.target.value))} className="min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" /></div>
          <div><label htmlFor="expense-direction" className="mb-1 block text-xs font-medium text-slate-600">Order</label><select id="expense-direction" value={direction} onChange={(event) => resetPage(() => setDirection(event.target.value as "asc" | "desc"))} className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10"><option value="desc">Descending</option><option value="asc">Ascending</option></select></div>
          <button type="button" onClick={() => { setDraftSearch(""); setSearch(""); setCategory(""); setMerchant(""); setDateFrom(""); setDateTo(""); setOrderBy("expense_date"); setDirection("desc"); setOffset(0); }} className="min-h-11 self-end rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Clear filters</button>
        </div>
        {dateFrom && dateTo && dateFrom > dateTo && <p role="alert" className="mt-3 text-sm text-red-700">The start date must be on or before the end date.</p>}
      </section>

      {expensesQuery.isPending ? <div className="space-y-3" aria-label="Loading expenses">{Array.from({ length: 5 }, (_, index) => <div key={index} className="h-16 animate-pulse rounded-xl bg-white" />)}</div> : null}
      {expensesQuery.isError && <section role="alert" className="rounded-2xl border border-red-200 bg-white p-6"><h2 className="font-semibold text-slate-900">Expenses could not be loaded</h2><p className="mt-2 text-sm text-slate-600">{getApiErrorMessage(expensesQuery.error, "Check your connection and try again.")}</p><button type="button" onClick={() => void expensesQuery.refetch()} className="mt-4 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white">Try again</button></section>}
      {page && !expensesQuery.isPending && !expensesQuery.isError && (
        <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-4"><p className="text-sm font-medium text-slate-700"><span className="tabular-nums">{page.total}</span> {page.total === 1 ? "record" : "records"}</p><p className="text-xs text-slate-500">Amounts show their confirmed code; unknown currency remains explicit.</p></div>
          {page.items.length === 0 ? <div className="px-6 py-14 text-center"><h2 className="font-semibold text-slate-900">{page.total === 0 ? "No expenses found" : "No records on this page"}</h2><p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">{page.total === 0 ? "Add an expense or adjust your filters to see records here." : "Try a different page or adjust your filters."}</p>{page.total === 0 && <Link to="/expenses/new" className="mt-5 inline-flex rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white">Add expense</Link>}</div> : (
            <div className="overflow-x-auto"><table className="w-full min-w-[800px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th scope="col" className="px-5 py-3 font-semibold">Date</th><th scope="col" className="px-5 py-3 font-semibold">Merchant</th><th scope="col" className="px-5 py-3 font-semibold">Category</th><th scope="col" className="px-5 py-3 text-right font-semibold">Recorded amount</th><th scope="col" className="px-5 py-3 font-semibold">Notes</th><th scope="col" className="px-5 py-3 text-right font-semibold">Actions</th></tr></thead><tbody className="divide-y divide-slate-100">{page.items.map((expense) => <tr key={expense.id} className="hover:bg-slate-50/70"><td className="whitespace-nowrap px-5 py-4 text-slate-600">{formatDate(expense.expense_date)}</td><td className="max-w-52 truncate px-5 py-4 font-medium text-slate-900">{expense.merchant}</td><td className="px-5 py-4"><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-slate-700">{expense.category}</span></td><td className="whitespace-nowrap px-5 py-4 text-right font-semibold tabular-nums">{formatAmount(expense.amount)} <span className="text-xs font-medium text-slate-500">{expense.currency_code ?? "Unknown currency"}</span></td><td className="max-w-56 truncate px-5 py-4 text-slate-500" title={expense.notes || undefined}>{expense.notes || "—"}</td><td className="whitespace-nowrap px-5 py-4 text-right"><Link to={`/expenses/${expense.id}/edit`} className="font-medium text-blue-700 hover:underline">Edit<span className="sr-only"> {expense.merchant}</span></Link><button type="button" disabled={deleteMutation.isPending} onClick={() => void removeExpense(expense)} className="ml-4 font-medium text-red-700 hover:underline disabled:opacity-50">Delete<span className="sr-only"> {expense.merchant}</span></button></td></tr>)}</tbody></table></div>
          )}
          {page.total > pageSize && <nav aria-label="Expense pages" className="flex items-center justify-between border-t border-slate-100 px-5 py-4"><p aria-live="polite" className="text-sm text-slate-600">Page {currentPage} of {totalPages}</p><div className="flex gap-2"><button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - pageSize))} className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50">Previous</button><button type="button" disabled={offset + pageSize >= page.total} onClick={() => setOffset(offset + pageSize)} className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50">Next</button></div></nav>}
        </section>
      )}
    </div>
  );
}

export default Expenses;
