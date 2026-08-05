import MainLayout from "../../components/layout/MainLayout";
import Container from "../../components/ui/Container";
import DashboardHeader from "../../components/dashboard/DashboardHeader";
import SummaryCard from "../../components/dashboard/SummaryCard";
import RecentExpensesTable from "../../components/dashboard/RecentExpensesTable";
import MonthlyExpenseChart from "../../components/dashboard/MonthlyExpenseChart";

import { useEffect, useState } from "react";
import { getExpenses } from "../../api/expense";
import type { Expense } from "../../types/expense";

const summaryData = [
  {
    title: "Total Expenses",
    value: "₹24,800",
    subtitle: "+12% this month",
  },
  {
    title: "Receipts",
    value: "152",
    subtitle: "Uploaded",
  },
  {
    title: "Pending Review",
    value: "7",
    subtitle: "Needs Attention",
  },
];

function Dashboard() {
  const [expenses, setExpenses] = useState<Expense[]>([]);

  useEffect(() => {
    async function loadExpenses() {
      try {
        const data = await getExpenses();
        console.log(data);
        setExpenses(data);
      } catch (error) {
        console.error(error);
      }
    }

    loadExpenses();
  }, []);
  return (
    <MainLayout>
      <Container>
        <DashboardHeader />
        <p className="text-sm text-gray-500">
          Loaded Expenses: {expenses.length}
        </p>

        <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
          {summaryData.map((item) => (
            <SummaryCard
              key={item.title}
              title={item.title}
              value={item.value}
              subtitle={item.subtitle}
            />
          ))}
        </div>
        <MonthlyExpenseChart />
        <RecentExpensesTable expenses={expenses}/>
      </Container>
    </MainLayout>
  );
}

export default Dashboard;