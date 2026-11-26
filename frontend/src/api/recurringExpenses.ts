import api from "./client";

export type RecurrenceInterval = "weekly" | "monthly" | "quarterly" | "yearly";
export type RecurrenceStatus = "suggested" | "confirmed" | "dismissed" | "inactive";

export interface SupportingExpense {
  expense_id: number;
  expense_date: string;
  amount: string;
  currency_code: string;
}

export interface RecurringExpense {
  id: number;
  merchant: string;
  interval: RecurrenceInterval;
  status: RecurrenceStatus;
  expected_amount: string;
  currency_code: string;
  amount_variation_percent: string;
  evidence_level: "moderate" | "strong";
  evidence_count: number;
  first_expense_date: string | null;
  last_expense_date: string | null;
  confirmed_at: string | null;
  explanation: string;
  supporting_expenses: SupportingExpense[];
}

export interface RecurrenceCollection {
  items: RecurringExpense[];
  currency_status: "configured" | "mixed" | "empty";
  currency_note: string;
}

export const getRecurringExpenses = async (): Promise<RecurrenceCollection> =>
  (await api.get<RecurrenceCollection>("/recurring-expenses")).data;

export const detectRecurringExpenses = async (): Promise<RecurrenceCollection> =>
  (await api.post<RecurrenceCollection>("/recurring-expenses/detect")).data;

export const confirmRecurringExpense = async (id: number, correction: { interval: RecurrenceInterval; expected_amount: string }) =>
  (await api.post<RecurringExpense>(`/recurring-expenses/${id}/confirm`, correction)).data;

export const updateRecurringExpense = async (id: number, correction: { interval: RecurrenceInterval; expected_amount: string }) =>
  (await api.patch<RecurringExpense>(`/recurring-expenses/${id}`, correction)).data;

export const dismissRecurringExpense = async (id: number) => api.post(`/recurring-expenses/${id}/dismiss`);
export const deactivateRecurringExpense = async (id: number) => api.post(`/recurring-expenses/${id}/deactivate`);
