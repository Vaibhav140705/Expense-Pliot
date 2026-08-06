import Card from "../ui/Card";
import type { Expense } from "../../types/expense";
import { formatDate } from "../../utils/date";
import { Link } from "react-router-dom";
//import { deleteExpense } from "../../api/expense";
import { useDeleteExpense } from "../../hooks/useExpenseMutations";

interface RecentExpensesTableProps {
  expenses: Expense[];
}

function RecentExpensesTable({
  expenses,
}: RecentExpensesTableProps) {
  const deleteMutation = useDeleteExpense();

  const handleDelete = async (
      id: number
  ) => {

      const confirmed = window.confirm(
          "Delete this expense?"
      );

      if (!confirmed) return;

      try {

          await deleteMutation.mutateAsync(id);

      } catch {

          alert("Delete failed");

      }

  };

  return (
    <Card className="mt-8">
      <h2 className="mb-6 text-xl font-semibold">
        Recent Expenses
      </h2>

      <div className="overflow-x-auto">
        <table className="min-w-full">
          <thead>
            <tr className="border-b border-slate-200 text-left text-slate-500">
              <th className="pb-3">Date</th>
              <th className="pb-3">Merchant</th>
              <th className="pb-3">Category</th>
              <th className="pb-3">Amount</th>
              <th className="pb-3">Status</th>
              <th className="pb-3">Actions</th>
            </tr>
          </thead>

          <tbody>
            {expenses.map((expense) => (
              <tr
                key={expense.id}
                className="border-b border-slate-100 hover:bg-slate-50"
              >
                <td className="py-4">
                  {formatDate(expense.expense_date)}
                </td>

                <td>{expense.merchant}</td>

                <td>{expense.category}</td>

                <td className="font-semibold">
                  ₹{expense.amount}
                </td>

                <td>
                  <span className="rounded-full bg-green-100 px-3 py-1 text-sm text-green-700">
                    Completed
                  </span>
                </td>

                <td className="space-x-3">

                  <Link
                    to={`/expenses/${expense.id}/edit`}
                    className="text-blue-600"
                  >
                    Edit
                  </Link>

                  <button
                    onClick={() => handleDelete(expense.id)}
                    className="text-red-600"
                  >
                    Delete
                  </button>

                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export default RecentExpensesTable;