import Card from "../ui/Card";
import type { Expense } from "../../types/expense";
import { formatDate } from "../../utils/date";

interface RecentExpensesTableProps {
  expenses: Expense[];
}

function RecentExpensesTable({
  expenses,
}: RecentExpensesTableProps) {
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
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export default RecentExpensesTable;