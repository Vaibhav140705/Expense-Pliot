import api from "./client";
import type { ExpenseFormData } from "../schemas/expenseSchema";

export const getExpenses = async () => {
  const response = await api.get("/expenses");
  return response.data;
};

export const createExpense = async (
  data: ExpenseFormData,
) => {
  const response = await api.post(
    "/expenses",
    data,
  );

  return response.data;
};