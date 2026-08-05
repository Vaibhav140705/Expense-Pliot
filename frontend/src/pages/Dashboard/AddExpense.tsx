import MainLayout from "../../components/layout/MainLayout";
import Container from "../../components/ui/Container";

function AddExpense() {
  return (
    <MainLayout>
      <Container>
        <div className="mx-auto mt-8 max-w-2xl rounded-xl bg-white p-8 shadow">
            <h2 className="mb-6 text-2xl font-semibold">
                New Expense
            </h2>

            <div className="space-y-5">
                <input
                    type="text"
                    placeholder="Merchant"
                    className="w-full rounded-lg border p-3"
                />

                <input
                    type="text"
                    placeholder="Category"
                    className="w-full rounded-lg border p-3"
                />

                <input    
                    type="number"
                    placeholder="Amount"
                    className="w-full rounded-lg border p-3"
                />

                <input
                    type="date"
                    className="w-full rounded-lg border p-3"
                />

                <textarea
                    placeholder="Notes"
                    rows={4}
                    className="w-full rounded-lg border p-3"
                />

                <button className="rounded-lg bg-blue-600 px-6 py-3 text-white hover:bg-blue-700">
                    Save Expense
                </button>
            </div>
        </div>
    </Container>
    </MainLayout>
  );
}

export default AddExpense;