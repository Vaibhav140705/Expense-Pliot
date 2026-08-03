import Button from "../common/Button";

const today = new Date().toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
});

function DashboardHeader() {
  return (
    <div className="mb-8 flex items-center justify-between">
      <div>
        <h1 className="text-4xl font-bold">
          Dashboard
        </h1>

        <p className="mt-2 text-slate-500">
          Welcome back! Here's an overview of your expenses.
        </p>

        <p className="mt-1 text-sm text-slate-400">
            {today}
        </p>
      </div>

      <Button>
        + Add Expense
      </Button>
    </div>
  );
}



export default DashboardHeader;

