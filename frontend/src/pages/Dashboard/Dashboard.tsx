import MainLayout from "../../components/layout/MainLayout";
import Container from "../../components/ui/Container";
import DashboardHeader from "../../components/dashboard/DashboardHeader";
import SummaryCard from "../../components/dashboard/SummaryCard";
import RecentExpensesTable from "../../components/dashboard/RecentExpensesTable";
import MonthlyExpenseChart from "../../components/dashboard/MonthlyExpenseChart";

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
  return (
    <MainLayout>
      <Container>
        <DashboardHeader />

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
        <RecentExpensesTable />
      </Container>
    </MainLayout>
  );
}

export default Dashboard;