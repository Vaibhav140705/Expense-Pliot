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

export const updateExpense = async (
  id: number,
  data: ExpenseFormData,
) => {
  const response = await api.put(
    `/expenses/${id}`,
    data,
  );

  return response.data;
};

export const getExpense = async (
  id: number,
) => {
  const response = await api.get(
    `/expenses/${id}`,
  );

  return response.data;
};

export const deleteExpense = async (
  id: number,
) => {
  await api.delete(`/expenses/${id}`);
};