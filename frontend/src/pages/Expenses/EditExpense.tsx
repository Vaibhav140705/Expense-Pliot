import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import toast from "react-hot-toast";

import MainLayout from "../../components/layout/MainLayout";
import Container from "../../components/ui/Container";
import ExpenseForm from "../../components/forms/ExpenseForm";
import { useUpdateExpense } from "../../hooks/useExpenseMutations";

import {
  getExpense,
} from "../../api/expense";

import type { ExpenseFormData } from "../../schemas/expenseSchema";

function EditExpense() {
  const { id } = useParams();

  const navigate = useNavigate();

  const [expense, setExpense] =
    useState<ExpenseFormData>();

  const [loading, setLoading] =
    useState(true);

  const [isSubmitting, setIsSubmitting] =
    useState(false);

  const updateMutation = useUpdateExpense();

  useEffect(() => {
    async function loadExpense() {
      try {
        const data = await getExpense(
          Number(id),
        );

        setExpense(data);
      } catch {
        toast.error(
          "Unable to load expense."
        );
      } finally {
        setLoading(false);
      }
    }

    loadExpense();
  }, [id]);

  async function handleSubmit(
    data: ExpenseFormData,
  ) {
    try {
      setIsSubmitting(true);

      await updateMutation.mutateAsync({
        id: Number(id),
        data,
      });

      toast.success(
        "Expense updated!"
      );

      navigate("/dashboard");
    } catch {
      toast.error(
        "Update failed."
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  if (loading)
    return <p>Loading...</p>;

  return (
    <MainLayout>
      <Container>
        <div className="mx-auto mt-8 max-w-2xl rounded-xl bg-white p-8 shadow">
          <h1 className="mb-6 text-3xl font-bold">
            Edit Expense
          </h1>

          <ExpenseForm
            defaultValues={expense}
            onSubmit={handleSubmit}
            isSubmitting={isSubmitting}
          />
        </div>
      </Container>
    </MainLayout>
  );
}

export default EditExpense;