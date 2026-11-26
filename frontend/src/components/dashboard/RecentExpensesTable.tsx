import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useDeleteExpense } from "../../hooks/useExpenseMutations";
import type { Expense } from "../../types/expense";
import { formatDate } from "../../utils/date";
import { getApiErrorMessage } from "../../utils/apiError";
import Card from "../ui/Card";

function rawAmount(value: number | string): string {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? numeric.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "—";
}

function RecentExpensesTable({ expenses }: { expenses: Expense[] }) {
  const deleteMutation = useDeleteExpense();

  const handleDelete = async (expense: Expense) => {
    if (!window.confirm(`Move the expense from ${expense.merchant} to deleted records?`)) return;
    try {
      await deleteMutation.mutateAsync(expense.id);
      toast.success("Expense moved to deleted records.");
    } catch (error) {
      toast.error(getApiErrorMessage(error, "Could not delete this expense. Please try again."));
    }
  };

  return (
    <Card className="min-w-0 overflow-hidden p-0">
      <div className="flex items-center justify-between gap-4 px-5 py-5 sm:px-6">
        <div><h2 className="text-base font-semibold text-slate-900">Recent expenses</h2><p className="mt-1 text-sm text-slate-500">Your latest recorded transactions</p></div>
        <Link to="/expenses" className="shrink-0 text-sm font-semibold text-blue-700 hover:text-blue-900">View all<span className="sr-only"> expenses</span></Link>
      </div>
      {expenses.length === 0 ? (
        <div className="border-t border-slate-100 px-6 py-12 text-center"><p className="font-medium text-slate-800">No expenses yet</p><p className="mt-1 text-sm text-slate-500">Add your first expense to start your overview.</p><Link to="/expenses/new" className="mt-4 inline-flex rounded-lg bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-800">Add an expense</Link></div>
      ) : (
        <div className="overflow-x-auto border-t border-slate-100">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th scope="col" className="px-6 py-3 font-semibold">Date</th><th scope="col" className="px-6 py-3 font-semibold">Merchant</th><th scope="col" className="px-6 py-3 font-semibold">Category</th><th scope="col" className="px-6 py-3 text-right font-semibold">Recorded amount</th><th scope="col" className="px-6 py-3 text-right font-semibold">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {expenses.map((expense) => (
                <tr key={expense.id} className="hover:bg-slate-50/80">
                  <td className="whitespace-nowrap px-6 py-4 text-slate-600">{formatDate(expense.expense_date)}</td>
                  <td className="px-6 py-4 font-medium text-slate-900">{expense.merchant}</td>
                  <td className="px-6 py-4"><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">{expense.category}</span></td>
                  <td className="whitespace-nowrap px-6 py-4 text-right font-semibold tabular-nums text-slate-900">{rawAmount(expense.amount)} <span className="text-xs font-medium text-slate-500">{expense.currency_code ?? "Unknown currency"}</span></td>
                  <td className="whitespace-nowrap px-6 py-4 text-right"><Link to={`/expenses/${expense.id}/edit`} className="font-medium text-blue-700 hover:underline">Edit</Link><button type="button" disabled={deleteMutation.isPending} onClick={() => void handleDelete(expense)} className="ml-4 font-medium text-red-700 hover:underline disabled:opacity-50">Delete<span className="sr-only"> {expense.merchant}</span></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

export default RecentExpensesTable;
