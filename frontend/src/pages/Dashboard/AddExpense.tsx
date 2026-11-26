import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import ExpenseForm from "../../components/forms/ExpenseForm";
import { useCreateExpense } from "../../hooks/useExpenseMutations";
import type { ExpenseFormData } from "../../schemas/expenseSchema";
import { getApiErrorMessage } from "../../utils/apiError";

function AddExpense() {
  const navigate = useNavigate();
  const createMutation = useCreateExpense();
  const [serverError, setServerError] = useState<string | null>(null);

  const handleSubmit = async (data: ExpenseFormData) => {
    setServerError(null);
    if (!data.currency_code) {
      setServerError("Choose a currency before saving a new expense.");
      return;
    }
    try {
      await createMutation.mutateAsync({ ...data, currency_code: data.currency_code, notes: data.notes?.trim() || null });
      toast.success("Expense saved.");
      navigate("/expenses", { replace: true });
    } catch (error) {
      setServerError(getApiErrorMessage(error, "We couldn’t save this expense. Check the fields and try again."));
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div><Link to="/expenses" className="text-sm font-semibold text-blue-700 hover:underline">← Back to expenses</Link><h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-950">Add an expense</h1><p className="mt-1 text-sm text-slate-600">Enter the details as they appear in your records.</p></div>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8"><ExpenseForm requireCurrency onSubmit={handleSubmit} isSubmitting={createMutation.isPending} serverError={serverError} submitLabel="Save expense" /></section>
    </div>
  );
}

export default AddExpense;
