import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Card from "../ui/Card";
import type { SpendingPoint } from "../../types/expense";

function labelMonth(value: string): string {
  const [year, month] = value.split("-").map(Number);
  return new Intl.DateTimeFormat(undefined, { month: "short", year: "2-digit" }).format(new Date(year, month - 1, 1));
}

function MonthlyExpenseChart({ points }: { points: SpendingPoint[] }) {
  const currencies = [...new Set(points.map((point) => point.currency_code).filter((code): code is string => Boolean(code)))];
  const series = currencies.map((code) => ({
    code,
    data: points.filter((point) => point.currency_code === code && point.amount !== null)
      .map((point) => ({ month: labelMonth(point.label), amount: Number(point.amount) })),
  }));
  const hasUnknown = points.some((point) => point.currency_code === null);

  return (
    <Card className="min-w-0">
      <div className="mb-5"><h2 className="text-base font-semibold text-slate-900">Monthly recorded spending</h2><p className="mt-1 text-xs text-slate-500">Separate trend for each confirmed currency. Unknown currency values are not totaled.</p></div>
      {series.length === 0 ? <div className="grid h-64 place-items-center rounded-xl bg-slate-50 text-center text-sm text-slate-500">No confirmed-currency expenses are available to chart.</div> : (
        <div className="grid gap-5">
          {series.map(({ code, data }) => <section key={code} aria-label={`${code} monthly spending`}>
            <h3 className="mb-2 text-sm font-semibold text-slate-700">{code}</h3>
            {data.every((point) => point.amount === 0) ? <div className="grid h-48 place-items-center rounded-xl bg-slate-50 text-sm text-slate-500">Add {code} expenses to see the trend.</div> : <div className="h-56 w-full" role="img" aria-label={`Line chart showing monthly recorded amounts in ${code}`}>
              <ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -15 }}><CartesianGrid stroke="#e2e8f0" strokeDasharray="4 4" vertical={false} /><XAxis dataKey="month" tickLine={false} axisLine={false} tick={{ fill: "#64748b", fontSize: 12 }} /><YAxis tickLine={false} axisLine={false} tick={{ fill: "#64748b", fontSize: 11 }} tickFormatter={(value: number) => new Intl.NumberFormat(undefined, { notation: "compact" }).format(value)} /><Tooltip formatter={(value) => [`${Number(value).toFixed(2)} ${code}`, "Recorded amount"]} contentStyle={{ borderRadius: 12, border: "1px solid #e2e8f0" }} /><Line type="monotone" dataKey="amount" stroke="#2563eb" strokeWidth={3} dot={{ r: 4, fill: "#2563eb" }} activeDot={{ r: 6 }} /></LineChart></ResponsiveContainer>
            </div>}
          </section>)}
          {hasUnknown && <p role="note" className="text-xs text-amber-800">Some historical amounts have unknown currency and are excluded from these charts.</p>}
        </div>
      )}
      <details className="mt-3 text-sm text-slate-700">
        <summary className="w-fit cursor-pointer rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600">View chart data</summary>
        <table className="mt-2 w-full text-left"><caption className="sr-only">Monthly amounts separated by confirmed currency; unknown amounts are not totaled</caption><thead><tr><th scope="col" className="py-1">Month</th><th scope="col" className="py-1">Currency</th><th scope="col" className="py-1 text-right">Recorded amount</th></tr></thead><tbody>{points.map((point) => <tr key={`${point.label}-${point.currency_code ?? "unknown"}`}><th scope="row" className="py-1 font-normal">{labelMonth(point.label)}</th><td className="py-1">{point.currency_code ?? "Unknown currency"}</td><td className="py-1 text-right tabular-nums">{point.amount === null ? "Not totaled" : Number(point.amount).toFixed(2)}</td></tr>)}</tbody></table>
      </details>
    </Card>
  );
}

export default MonthlyExpenseChart;
