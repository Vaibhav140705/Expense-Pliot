import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Card from "../ui/Card";
import type { SpendingPoint } from "../../types/expense";

function CategorySpendingChart({ points }: { points: SpendingPoint[] }) {
  const currencies = [...new Set(points.map((point) => point.currency_code).filter((code): code is string => Boolean(code)))];
  const hasUnknown = points.some((point) => point.currency_code === null);
  return (
    <Card className="min-w-0">
      <div className="mb-5"><h2 className="text-base font-semibold text-slate-900">Recorded amount by category</h2><p className="mt-1 text-xs text-slate-500">Separate chart per confirmed currency; unknown values are not totaled.</p></div>
      {currencies.length === 0 ? <div className="grid h-64 place-items-center rounded-xl bg-slate-50 text-center text-sm text-slate-500">No confirmed-currency expenses are available to chart.</div> : <div className="grid gap-5">
        {currencies.map((code) => {
          const data = points.filter((point) => point.currency_code === code && point.amount !== null).map((point) => ({ category: point.label, amount: Number(point.amount) }));
          return <section key={code} aria-label={`${code} spending by category`}><h3 className="mb-2 text-sm font-semibold text-slate-700">{code}</h3><div className="h-56 w-full" role="img" aria-label={`Bar chart showing recorded expense amounts by category in ${code}`}>
            <ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -15 }}><CartesianGrid stroke="#e2e8f0" strokeDasharray="4 4" vertical={false} /><XAxis dataKey="category" tickLine={false} axisLine={false} tick={{ fill: "#64748b", fontSize: 11 }} /><YAxis tickLine={false} axisLine={false} tick={{ fill: "#64748b", fontSize: 11 }} tickFormatter={(value: number) => new Intl.NumberFormat(undefined, { notation: "compact" }).format(value)} /><Tooltip formatter={(value) => [`${Number(value).toFixed(2)} ${code}`, "Recorded amount"]} contentStyle={{ borderRadius: 12, border: "1px solid #e2e8f0" }} /><Bar dataKey="amount" fill="#4f46e5" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer>
          </div></section>;
        })}
        {hasUnknown && <p role="note" className="text-xs text-amber-800">Some historical amounts have unknown currency and are excluded from these charts.</p>}
      </div>}
      <details className="mt-3 text-sm text-slate-700">
        <summary className="w-fit cursor-pointer rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600">View chart data</summary>
        <table className="mt-2 w-full text-left"><caption className="sr-only">Recorded amount by category, separated by confirmed currency</caption><thead><tr><th scope="col" className="py-1">Category</th><th scope="col" className="py-1">Currency</th><th scope="col" className="py-1 text-right">Recorded amount</th></tr></thead><tbody>{points.map((point) => <tr key={`${point.label}-${point.currency_code ?? "unknown"}`}><th scope="row" className="py-1 font-normal">{point.label}</th><td className="py-1">{point.currency_code ?? "Unknown currency"}</td><td className="py-1 text-right tabular-nums">{point.amount === null ? "Not totaled" : Number(point.amount).toFixed(2)}</td></tr>)}</tbody></table>
      </details>
    </Card>
  );
}

export default CategorySpendingChart;
