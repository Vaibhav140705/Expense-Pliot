import api from "./client";
import type { ExpenseFormData } from "../schemas/expenseSchema";
import type { Expense } from "../types/expense";

export interface ExpenseFilters {
  q?: string;
  category?: string;
  merchant?: string;
  date_from?: string;
  date_to?: string;
  order_by?: "expense_date" | "created_at" | "amount" | "merchant" | "category";
  direction?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export interface ExpensePage {
  items: Expense[];
  total: number;
  limit: number;
  offset: number;
}

export type ExpensePayload = Omit<ExpenseFormData, "notes" | "currency_code"> & { currency_code: string | null; notes: string | null };

export const getExpenses = async (filters: ExpenseFilters = {}): Promise<ExpensePage> => {
  const response = await api.get<Expense[]>("/expenses", { params: filters });
  return {
    items: response.data,
    total: Number(response.headers["x-total-count"] ?? response.data.length),
    limit: Number(response.headers["x-limit"] ?? filters.limit ?? response.data.length),
    offset: Number(response.headers["x-offset"] ?? filters.offset ?? 0),
  };
};

export const createExpense = async (
  data: ExpensePayload,
) => {
  const response = await api.post(
    "/expenses",
    data,
  );

  return response.data;
};

export const updateExpense = async (
  id: number,
  data: ExpensePayload,
) => {
  const response = await api.put(
    `/expenses/${id}`,
    data,
  );

  return response.data;
};

export const getExpense = async (id: number): Promise<Expense> => {
  const response = await api.get<Expense>(
    `/expenses/${id}`,
  );

  return response.data;
};

export const deleteExpense = async (
  id: number,
) => {
  await api.delete(`/expenses/${id}`);
};
