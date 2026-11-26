import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { expenseCreateSchema, expenseSchema, type ExpenseFormData } from "../../schemas/expenseSchema";
import { currencyCodes } from "../../constants/currencyCodes";

interface ExpenseFormProps {
  onSubmit: (data: ExpenseFormData) => void | Promise<void>;
  defaultValues?: Partial<ExpenseFormData>;
  isSubmitting?: boolean;
  submitLabel?: string;
  serverError?: string | null;
  requireCurrency?: boolean;
}

const localDate = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};

function ExpenseForm({ onSubmit, defaultValues, isSubmitting = false, submitLabel = "Save expense", serverError, requireCurrency = false }: ExpenseFormProps) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm<ExpenseFormData>({
    resolver: zodResolver(requireCurrency ? expenseCreateSchema : expenseSchema),
    defaultValues: { merchant: "", category: "", amount: undefined, currency_code: "", expense_date: localDate(), notes: "", ...defaultValues },
  });

  useEffect(() => {
    if (defaultValues) reset({ merchant: "", category: "", amount: undefined, currency_code: "", expense_date: localDate(), notes: "", ...defaultValues });
  }, [defaultValues, reset]);

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
      {serverError && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{serverError}</div>}
      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <label htmlFor="expense-merchant" className="mb-1.5 block text-sm font-medium text-slate-800">Merchant</label>
          <input id="expense-merchant" autoComplete="organization" maxLength={255} {...register("merchant")} aria-invalid={Boolean(errors.merchant)} aria-describedby={errors.merchant ? "expense-merchant-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="e.g. Local Supply Co." />
          {errors.merchant && <p id="expense-merchant-error" role="alert" className="mt-1.5 text-sm text-red-700">{errors.merchant.message}</p>}
        </div>
        <div>
          <label htmlFor="expense-category" className="mb-1.5 block text-sm font-medium text-slate-800">Category</label>
          <input id="expense-category" maxLength={100} {...register("category")} aria-invalid={Boolean(errors.category)} aria-describedby={errors.category ? "expense-category-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="e.g. Supplies" />
          {errors.category && <p id="expense-category-error" role="alert" className="mt-1.5 text-sm text-red-700">{errors.category.message}</p>}
        </div>
        <div>
          <label htmlFor="expense-amount" className="mb-1.5 block text-sm font-medium text-slate-800">Amount</label>
          <input id="expense-amount" type="number" inputMode="decimal" min="0.01" max="99999999.99" step="0.01" {...register("amount", { valueAsNumber: true })} aria-invalid={Boolean(errors.amount)} aria-describedby={errors.amount ? "expense-amount-error" : "expense-amount-help"} className="w-full rounded-xl border border-slate-300 px-4 py-3 tabular-nums outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="0.00" />
          <p id="expense-amount-help" className="mt-1 text-xs text-slate-500">Enter the amount as recorded. Amount precision is limited to two decimal places.</p>
          {errors.amount && <p id="expense-amount-error" role="alert" className="mt-1 text-sm text-red-700">{errors.amount.message}</p>}
        </div>
        <div>
          <label htmlFor="expense-currency" className="mb-1.5 block text-sm font-medium text-slate-800">Currency {requireCurrency ? <span aria-hidden="true">*</span> : <span className="font-normal text-slate-500">(leave blank to keep unknown)</span>}</label>
          <select id="expense-currency" required={requireCurrency} {...register("currency_code")} aria-invalid={Boolean(errors.currency_code)} aria-describedby={errors.currency_code ? "expense-currency-error" : "expense-currency-help"} className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10">
            <option value="">{requireCurrency ? "Select a currency" : "Unknown / not confirmed"}</option>
            {currencyCodes.map((code) => <option key={code} value={code}>{code}</option>)}
          </select>
          <p id="expense-currency-help" className="mt-1 text-xs text-slate-500">Currency is explicit. Historical records remain unknown until you confirm them.</p>
          {errors.currency_code && <p id="expense-currency-error" role="alert" className="mt-1 text-sm text-red-700">{errors.currency_code.message}</p>}
        </div>
        <div>
          <label htmlFor="expense-date" className="mb-1.5 block text-sm font-medium text-slate-800">Expense date</label>
          <input id="expense-date" type="date" {...register("expense_date")} aria-invalid={Boolean(errors.expense_date)} aria-describedby={errors.expense_date ? "expense-date-error" : undefined} className="w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" />
          {errors.expense_date && <p id="expense-date-error" role="alert" className="mt-1.5 text-sm text-red-700">{errors.expense_date.message}</p>}
        </div>
      </div>
      <div>
        <label htmlFor="expense-notes" className="mb-1.5 block text-sm font-medium text-slate-800">Notes <span className="font-normal text-slate-500">(optional)</span></label>
        <textarea id="expense-notes" rows={4} maxLength={5000} {...register("notes")} aria-invalid={Boolean(errors.notes)} aria-describedby={errors.notes ? "expense-notes-error" : undefined} className="w-full resize-y rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-blue-600 focus:ring-4 focus:ring-blue-600/10" placeholder="Add a note for your records" />
        {errors.notes && <p id="expense-notes-error" role="alert" className="mt-1 text-sm text-red-700">{errors.notes.message}</p>}
      </div>
      <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
        <button type="submit" disabled={isSubmitting} className="min-h-11 rounded-xl bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:cursor-not-allowed disabled:opacity-60">{isSubmitting ? "Saving…" : submitLabel}</button>
      </div>
    </form>
  );
}

export default ExpenseForm;
