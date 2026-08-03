import Card from "../ui/Card";

const expenses = [
  {
    id: 1,
    date: "02 Aug 2026",
    merchant: "Amazon",
    category: "Shopping",
    amount: "₹2,499",
    status: "Completed",
  },
  {
    id: 2,
    date: "01 Aug 2026",
    merchant: "Uber",
    category: "Travel",
    amount: "₹350",
    status: "Completed",
  },
  {
    id: 3,
    date: "31 Jul 2026",
    merchant: "Starbucks",
    category: "Food",
    amount: "₹420",
    status: "Pending",
  },
];

function RecentExpensesTable() {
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
                <td className="py-4">{expense.date}</td>

                <td>{expense.merchant}</td>

                <td>{expense.category}</td>

                <td className="font-semibold">
                  {expense.amount}
                </td>

                <td>
                  <span
                    className={`rounded-full px-3 py-1 text-sm ${
                      expense.status === "Completed"
                        ? "bg-green-100 text-green-700"
                        : "bg-yellow-100 text-yellow-700"
                    }`}
                  >
                    {expense.status}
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