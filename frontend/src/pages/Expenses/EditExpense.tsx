import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import toast from "react-hot-toast";
import ExpenseForm from "../../components/forms/ExpenseForm";
import { useUpdateExpense } from "../../hooks/useExpenseMutations";
import { getExpense } from "../../api/expense";
import type { ExpenseFormData } from "../../schemas/expenseSchema";
import { getApiErrorMessage } from "../../utils/apiError";

function EditExpense() {
  const { id: idParam } = useParams();
  const id = Number(idParam);
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const expenseQuery = useQuery({
    queryKey: ["expense", id],
    queryFn: () => getExpense(id),
    enabled: Number.isSafeInteger(id) && id > 0,
  });
  const defaults = useMemo<Partial<ExpenseFormData> | undefined>(() => {
    const expense = expenseQuery.data;
    if (!expense) return undefined;
    return {
      merchant: expense.merchant,
      category: expense.category,
      amount: Number(expense.amount),
      currency_code: expense.currency_code ?? "",
      expense_date: expense.expense_date,
      notes: expense.notes ?? "",
    };
  }, [expenseQuery.data]);
  const updateMutation = useUpdateExpense();

  const handleSubmit = async (data: ExpenseFormData) => {
    setServerError(null);
    try {
      await updateMutation.mutateAsync({ id, data: { ...data, currency_code: data.currency_code || null, notes: data.notes?.trim() || null } });
      toast.success("Expense updated.");
      navigate("/expenses", { replace: true });
    } catch (error) {
      setServerError(getApiErrorMessage(error, "We couldn’t update this expense. Please try again."));
    }
  };

  if (!Number.isSafeInteger(id) || id < 1) return <section role="alert" className="rounded-2xl border border-red-200 bg-white p-6"><h1 className="font-semibold">Invalid expense</h1><p className="mt-2 text-sm text-slate-600">The requested expense ID is not valid.</p><Link to="/expenses" className="mt-4 inline-block text-sm font-semibold text-blue-700">Return to expenses</Link></section>;
  if (expenseQuery.isPending) return <div className="h-80 animate-pulse rounded-2xl bg-white" aria-label="Loading expense" />;
  if (expenseQuery.isError || !expenseQuery.data) return <section role="alert" className="rounded-2xl border border-red-200 bg-white p-6"><h1 className="font-semibold">Expense could not be loaded</h1><p className="mt-2 text-sm text-slate-600">{getApiErrorMessage(expenseQuery.error, "This record may have been removed or is unavailable to your account.")}</p><button type="button" onClick={() => void expenseQuery.refetch()} className="mt-4 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white">Try again</button><Link to="/expenses" className="ml-4 text-sm font-semibold text-blue-700">Return to expenses</Link></section>;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div><Link to="/expenses" className="text-sm font-semibold text-blue-700 hover:underline">← Back to expenses</Link><h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-950">Edit expense</h1><p className="mt-1 text-sm text-slate-600">Update the details for {expenseQuery.data.merchant}.</p></div>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-8"><ExpenseForm key={expenseQuery.data.id} defaultValues={defaults} onSubmit={handleSubmit} isSubmitting={updateMutation.isPending} serverError={serverError} submitLabel="Save changes" /></section>
    </div>
  );
}

export default EditExpense;
