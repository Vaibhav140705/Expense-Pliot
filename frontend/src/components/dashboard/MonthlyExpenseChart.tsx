import Card from "../ui/Card";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";

const monthlyData = [
  { month: "Jan", expense: 12000 },
  { month: "Feb", expense: 18000 },
  { month: "Mar", expense: 16000 },
  { month: "Apr", expense: 24000 },
  { month: "May", expense: 21000 },
  { month: "Jun", expense: 24800 },
];

function MonthlyExpenseChart() {
  return (
    <Card className="mt-8">
      <h2 className="mb-6 text-xl font-semibold">
        Monthly Spending
      </h2>

      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={monthlyData}>
            <CartesianGrid strokeDasharray="3 3" />

            <XAxis dataKey="month" />

            <YAxis />

            <Tooltip />

            <Line
              type="monotone"
              dataKey="expense"
              stroke="#2563eb"
              strokeWidth={3}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

export default MonthlyExpenseChart;