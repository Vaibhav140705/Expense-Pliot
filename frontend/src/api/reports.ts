import api from "./client";

export type ReportFilters = {
  period: "this_month" | "last_month" | "last_3_months" | "last_6_months" | "this_year" | "last_year" | "custom";
  start_date?: string;
  end_date?: string;
  category?: string;
  merchant?: string;
  search?: string;
  page?: number;
  page_size?: number;
  sort_by?: "expense_date" | "merchant" | "category" | "amount";
  direction?: "asc" | "desc";
};

export interface ReportOverview {
  period: string; start_date: string; end_date: string; total_amount: string | null; expense_count: number;
  average_amount: string | null; highest_amount: string | null; lowest_amount: string | null;
  distinct_merchants: number; distinct_categories: number; previous_total: string | null; change_amount: string | null;
  change_percent: string | null; currency_code: string | null; currency_status: "configured" | "unknown" | "mixed" | "empty"; currency_note: string;
  totals_by_currency: CurrencyTotal[];
}
export interface CurrencyTotal { currency_code: string | null; amount: string | null; expense_count: number }
export type CurrencyStatus = "configured" | "unknown" | "mixed" | "empty";
export interface CategoryRow { category: string; currency_code: string | null; total_amount: string | null; expense_count: number; average_amount: string | null; percentage: string | null }
export interface CategoryReport { categories: CategoryRow[]; currency_status: CurrencyStatus; highest_spending_category: string | null; lowest_spending_category: string | null }
export interface MerchantRow { merchant: string; currency_code: string | null; total_amount: string | null; transaction_count: number; average_amount: string | null; highest_transaction: string | null; percentage: string | null }
export interface MerchantReport { merchants: MerchantRow[]; currency_status: CurrencyStatus; total_merchants: number }
export interface TrendPoint { label: string; start_date: string; currency_code: string | null; total_amount: string | null; expense_count: number }
export interface TrendReport { granularity: "day" | "week" | "month"; points: TrendPoint[]; previous_total: string | null; change_amount: string | null; change_percent: string | null; currency_code: string | null; currency_status: CurrencyStatus }
export interface ReportExpense { expense_date: string; merchant: string; normalized_merchant: string | null; description: string | null; category: string; amount: string; currency_code: string | null; receipt_available: boolean; receipt_status: string | null; analysis_status: string | null; review_recommended: boolean }
export interface ExpenseReport { page: number; page_size: number; total: number; total_amount: string | null; currency_status: CurrencyStatus; totals_by_currency: CurrencyTotal[]; expenses: ReportExpense[] }
export interface TaxSummary { title: string; disclaimer: string; total_amount: string | null; currency_status: CurrencyStatus; totals_by_currency: CurrencyTotal[]; expense_count: number; receipt_count: number; expenses_without_receipt: number; uncategorized_count: number; manual_review_count: number; missing_information_count: number }

export const getReport = async <T>(section: string, filters: ReportFilters, extra: Record<string, string | number> = {}): Promise<T> => {
  const { data } = await api.get<T>(`/reports/${section}`, { params: { ...filters, ...extra } });
  return data;
};

export async function downloadReport(format: "csv" | "pdf", filters: ReportFilters, kind = "expenses"): Promise<void> {
  const { data } = await api.get<Blob>(`/reports/export/${format}`, {
    params: format === "csv" ? { ...filters, kind } : filters,
    responseType: "blob",
  });
  const url = URL.createObjectURL(data);
  const link = document.createElement("a");
  link.href = url;
  link.download = `expensepilot-${kind}-${filters.start_date ?? filters.period}.${format}`;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
