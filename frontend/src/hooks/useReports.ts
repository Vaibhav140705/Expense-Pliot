import { useQuery } from "@tanstack/react-query";
import { getReport, type CategoryReport, type ExpenseReport, type MerchantReport, type ReportFilters, type ReportOverview, type TaxSummary, type TrendReport } from "../api/reports";

export function useReports(filters: ReportFilters, merchantLimit: number, enabled = true) {
  const stableFilters = { ...filters };
  const categoryOptionsFilters = { ...stableFilters };
  delete categoryOptionsFilters.category;
  return {
    overview: useQuery({ queryKey: ["reports", "overview", stableFilters], queryFn: () => getReport<ReportOverview>("overview", stableFilters), staleTime: 30_000, enabled }),
    categories: useQuery({ queryKey: ["reports", "categories", stableFilters], queryFn: () => getReport<CategoryReport>("categories", stableFilters), staleTime: 30_000, enabled }),
    categoryOptions: useQuery({ queryKey: ["reports", "categories", categoryOptionsFilters], queryFn: () => getReport<CategoryReport>("categories", categoryOptionsFilters), staleTime: 30_000, enabled }),
    merchants: useQuery({ queryKey: ["reports", "merchants", stableFilters, merchantLimit], queryFn: () => getReport<MerchantReport>("merchants", stableFilters, { limit: merchantLimit }), staleTime: 30_000, enabled }),
    trends: useQuery({ queryKey: ["reports", "trends", stableFilters], queryFn: () => getReport<TrendReport>("trends", stableFilters), staleTime: 30_000, enabled }),
    expenses: useQuery({ queryKey: ["reports", "expenses", stableFilters], queryFn: () => getReport<ExpenseReport>("expenses", stableFilters), staleTime: 30_000, enabled }),
    tax: useQuery({ queryKey: ["reports", "tax-summary", stableFilters], queryFn: () => getReport<TaxSummary>("tax-summary", stableFilters), staleTime: 30_000, enabled }),
  };
}
