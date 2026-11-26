export interface Expense {
  id: number;
  merchant: string;
  category: string;
  amount: number | string;
  currency_code: string | null;
  expense_date: string;
  notes: string | null;
}

export interface SpendingPoint {
  label: string;
  currency_code: string | null;
  amount: number | string | null;
}

export interface CurrencyTotal { currency_code: string | null; amount: number | string | null; expense_count: number }

export interface DashboardSummary {
  total_expenses: number | string | null;
  current_month_expenses: number | string | null;
  totals_by_currency: CurrencyTotal[];
  current_month_totals_by_currency: CurrencyTotal[];
  expense_count: number;
  current_month_count: number;
  monthly_totals: SpendingPoint[];
  category_totals: SpendingPoint[];
  top_merchants: SpendingPoint[];
  recent_expenses: Expense[];
}
