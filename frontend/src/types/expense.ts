export interface Expense {
  id: number;
  merchant: string;
  category: string;
  amount: number;
  expense_date: string;
  notes: string | null;
}