import { useState } from "react";
import { useNavigate } from "react-router-dom";
import toast from "react-hot-toast";

import MainLayout from "../../components/layout/MainLayout";
import Container from "../../components/ui/Container";
import ExpenseForm from "../../components/forms/ExpenseForm";

import type { ExpenseFormData } from "../../schemas/expenseSchema";
import { useCreateExpense } from "../../hooks/useExpenseMutations";

function AddExpense() {
  const navigate = useNavigate();
  const createMutation = useCreateExpense();

  const [isSubmitting, setIsSubmitting] =
    useState(false);

  async function handleSubmit(
    data: ExpenseFormData,
  ) {
    try {
      setIsSubmitting(true);

      await createMutation.mutateAsync(data);

      toast.success(
        "Expense added successfully!"
      );

      navigate("/dashboard");
    } catch (error) {
      console.error(error);

      toast.error(
        "Failed to add expense."
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <MainLayout>
      <Container>
        <div className="mx-auto mt-8 max-w-2xl rounded-xl bg-white p-8 shadow">
          <h1 className="mb-6 text-3xl font-bold">
            Add Expense
          </h1>

          <ExpenseForm
            onSubmit={handleSubmit}
            isSubmitting={isSubmitting}
          />
        </div>
      </Container>
    </MainLayout>
  );
}

export default AddExpense;