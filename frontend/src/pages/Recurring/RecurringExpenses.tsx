import { useState, type ReactNode } from "react";
import { RefreshCw, Repeat2 } from "lucide-react";
import { useRecurringExpenses } from "../../hooks/useRecurringExpenses";
import type { RecurrenceInterval, RecurringExpense } from "../../api/recurringExpenses";

const intervalLabels: Record<RecurrenceInterval, string> = {
  weekly: "Weekly", monthly: "Monthly", quarterly: "Quarterly", yearly: "Yearly",
};
const money = (value: string) => new Intl.NumberFormat(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value));

function RecurringCard({ item, actions, busy }: {
  item: RecurringExpense;
  actions: ReturnType<typeof useRecurringExpenses>;
  busy: boolean;
}) {
  const [interval, setInterval] = useState<RecurrenceInterval>(item.interval);
  const [expectedAmount, setExpectedAmount] = useState(item.expected_amount);
  const invalidAmount = !/^\d{1,8}(\.\d{1,2})?$/.test(expectedAmount) || Number(expectedAmount) <= 0;
  const save = (confirm: boolean) => {
    if (invalidAmount) return;
    const payload = { id: item.id, interval, expected_amount: Number(expectedAmount).toFixed(2) };
    if (confirm) actions.confirm.mutate(payload);
    else actions.update.mutate(payload);
  };
  const label = item.status[0].toUpperCase() + item.status.slice(1);
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><div className="flex items-center gap-2"><Repeat2 size={18} aria-hidden="true" className="text-blue-700" /><h3 className="text-lg font-semibold text-slate-950">{item.merchant}</h3></div><p className="mt-1 text-sm text-slate-600">{intervalLabels[item.interval]} · typical amount {money(item.expected_amount)} {item.currency_code}</p></div>
        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${item.status === "confirmed" ? "bg-emerald-100 text-emerald-800" : item.status === "suggested" ? "bg-blue-100 text-blue-800" : "bg-slate-100 text-slate-700"}`}>{label}</span>
      </div>
      <p className="mt-4 text-sm leading-6 text-slate-700">{item.explanation}</p>
      <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Metric label="Supporting transactions" value={item.evidence_count} />
        <Metric label="Amount variation" value={`${item.amount_variation_percent}%`} />
        <Metric label="Evidence" value={item.evidence_level} />
        <Metric label="Observed period" value={item.first_expense_date && item.last_expense_date ? `${item.first_expense_date} – ${item.last_expense_date}` : "No active evidence"} />
      </dl>
      <details className="mt-4 rounded-xl border border-slate-200 p-3">
        <summary className="cursor-pointer text-sm font-medium text-slate-800 focus-visible:outline-2 focus-visible:outline-blue-600">View supporting transactions ({item.evidence_count})</summary>
        {item.supporting_expenses.length ? <div className="mt-3 overflow-x-auto"><table className="w-full min-w-72 text-left text-sm"><caption className="sr-only">Transactions supporting the {item.merchant} recurrence pattern</caption><thead><tr><th scope="col" className="border-b px-2 py-2">Date</th><th scope="col" className="border-b px-2 py-2 text-right">Amount</th></tr></thead><tbody>{item.supporting_expenses.map((expense) => <tr key={expense.expense_id}><td className="border-b px-2 py-2">{expense.expense_date}</td><td className="border-b px-2 py-2 text-right tabular-nums">{money(expense.amount)} {expense.currency_code}</td></tr>)}</tbody></table></div> : <p role="status" className="mt-3 text-sm text-slate-600">The supporting transactions are no longer active. Run detection again to refresh suggestions.</p>}
      </details>
      {(item.status === "suggested" || item.status === "confirmed") && <div className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <label className="text-sm font-medium text-slate-700">Recurrence<select value={interval} onChange={(event) => setInterval(event.target.value as RecurrenceInterval)} className="mt-1 min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 focus-visible:outline-2 focus-visible:outline-blue-600">{Object.entries(intervalLabels).map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select></label>
        <label className="text-sm font-medium text-slate-700">Expected amount ({item.currency_code})<input type="number" min="0.01" max="99999999.99" step="0.01" value={expectedAmount} onChange={(event) => setExpectedAmount(event.target.value)} aria-label={`Expected amount in ${item.currency_code} for ${item.merchant}`} aria-invalid={invalidAmount} aria-describedby={invalidAmount ? `recurrence-amount-error-${item.id}` : undefined} className="mt-1 min-h-11 w-full rounded-lg border border-slate-300 px-3 tabular-nums focus-visible:outline-2 focus-visible:outline-blue-600" />{invalidAmount && <span id={`recurrence-amount-error-${item.id}`} role="alert" className="mt-1 block text-xs text-red-700">Enter an amount greater than zero with at most two decimal places.</span>}</label>
        <div className="flex flex-wrap gap-2 sm:justify-end">{item.status === "suggested" ? <><button type="button" disabled={busy} onClick={() => save(true)} className="min-h-11 rounded-lg bg-blue-700 px-4 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50">Confirm</button><button type="button" disabled={busy} onClick={() => actions.dismiss.mutate(item.id)} className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">Dismiss</button></> : <><button type="button" disabled={busy} onClick={() => save(false)} className="min-h-11 rounded-lg border border-blue-700 px-4 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:opacity-50">Save changes</button><button type="button" disabled={busy} onClick={() => actions.deactivate.mutate(item.id)} className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">Deactivate</button></>}</div>
      </div>}
    </article>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return <div className="min-w-0 rounded-xl bg-slate-50 p-3"><dt className="text-xs text-slate-500">{label}</dt><dd className="mt-1 break-words text-sm font-semibold capitalize text-slate-900">{value}</dd></div>;
}

function RecurringExpenses() {
  const actions = useRecurringExpenses();
  const { data, isLoading, isError } = actions.query;
  const items = data?.items ?? [];
  const suggestions = items.filter((item) => item.status === "suggested");
  const confirmed = items.filter((item) => item.status === "confirmed");
  const history = items.filter((item) => item.status === "dismissed" || item.status === "inactive");
  const busy = actions.detect.isPending || actions.confirm.isPending || actions.dismiss.isPending || actions.update.isPending || actions.deactivate.isPending;
  return (
    <main className="mx-auto max-w-6xl space-y-6 pb-10">
      <header className="flex flex-wrap items-end justify-between gap-4"><div><p className="text-sm font-medium text-blue-700">Explainable insights</p><h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950 sm:text-3xl">Recurring expenses</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">Review repeated transactions and confirm patterns that reflect your bookkeeping. Suggestions never create future expenses.</p></div><button type="button" disabled={busy} onClick={() => actions.detect.mutate()} className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-blue-700 px-4 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-50"><RefreshCw size={16} aria-hidden="true" className={actions.detect.isPending ? "animate-spin" : ""} />{actions.detect.isPending ? "Checking transactions…" : "Find patterns"}</button></header>
      <aside role="note" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-950">{data?.currency_note ?? "Amounts are grouped by confirmed currency. Unknown-currency expenses are excluded from detection; no conversion is applied."} Detection uses active expenses only and requires at least three similar transactions.</aside>
      {actions.detect.isError && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">Could not analyze recurring patterns. Try again later.</p>}
      {(actions.confirm.isError || actions.dismiss.isError || actions.update.isError || actions.deactivate.isError) && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">That change could not be saved. Refresh the list and try again.</p>}
      {isError && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">Could not load recurring expenses.</p>}
      {isLoading ? <p role="status" className="rounded-xl bg-white p-8 text-center text-sm text-slate-600">Loading recurring expenses…</p> : <>
        <Section title="Suggestions" count={suggestions.length} empty="No suggestions yet. Select Find patterns to analyze your transaction history.">{suggestions.map((item) => <RecurringCard key={item.id} item={item} actions={actions} busy={busy} />)}</Section>
        <Section title="Confirmed recurring expenses" count={confirmed.length} empty="Confirmed recurring expenses will appear here.">{confirmed.map((item) => <RecurringCard key={item.id} item={item} actions={actions} busy={busy} />)}</Section>
        {history.length > 0 && <Section title="Dismissed or inactive" count={history.length} empty="">{history.map((item) => <RecurringCard key={item.id} item={item} actions={actions} busy={busy} />)}</Section>}
      </>}
    </main>
  );
}

function Section({ title, count, empty, children }: { title: string; count: number; empty: string; children: ReactNode }) {
  return <section aria-label={title} className="space-y-3"><div className="flex items-baseline justify-between"><h2 className="text-lg font-semibold text-slate-950">{title}</h2><span className="text-sm text-slate-500">{count}</span></div>{count ? children : <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-600">{empty}</p>}</section>;
}

export default RecurringExpenses;
