import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";

import { expenseSchema } from "../../schemas/expenseSchema";
import type { ExpenseFormData } from "../../schemas/expenseSchema";

import { useEffect } from "react";

interface ExpenseFormProps {
  onSubmit: (data: ExpenseFormData) => void;
  defaultValues?: Partial<ExpenseFormData>;
  isSubmitting?: boolean;
}

function ExpenseForm({
  onSubmit,
  defaultValues,
  isSubmitting = false,
}: ExpenseFormProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<ExpenseFormData>({
    resolver: zodResolver(expenseSchema),
    defaultValues,
  });
  useEffect(() => {
    if (defaultValues) {
      reset(defaultValues);
    }
  }, [defaultValues, reset]);

  return (
    <form
      onSubmit={handleSubmit(onSubmit)}
      className="space-y-5"
    >
      {/* Merchant */}
      <div>
        <input
          {...register("merchant")}
          placeholder="Merchant"
          className="w-full rounded-lg border p-3"
        />

        <p className="mt-1 text-sm text-red-500">
          {errors.merchant?.message}
        </p>
      </div>

      {/* Category */}
      <div>
        <input
          {...register("category")}
          placeholder="Category"
          className="w-full rounded-lg border p-3"
        />

        <p className="mt-1 text-sm text-red-500">
          {errors.category?.message}
        </p>
      </div>

      {/* Amount */}
      <div>
        <input
          type="number"
          step="0.01"
          {...register("amount", {
            valueAsNumber: true,
          })}
          placeholder="Amount"
          className="w-full rounded-lg border p-3"
        />

        <p className="mt-1 text-sm text-red-500">
          {errors.amount?.message}
        </p>
      </div>

      {/* Date */}
      <div>
        <input
          type="date"
          {...register("expense_date")}
          className="w-full rounded-lg border p-3"
        />

        <p className="mt-1 text-sm text-red-500">
          {errors.expense_date?.message}
        </p>
      </div>

      {/* Notes */}
      <textarea
        rows={4}
        {...register("notes")}
        placeholder="Notes"
        className="w-full rounded-lg border p-3"
      />

      <button
        disabled={isSubmitting}
        className="rounded-lg bg-blue-600 px-6 py-3 text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {isSubmitting ? "Saving..." : "Save Expense"}
      </button>
    </form>
  );
}

export default ExpenseForm;