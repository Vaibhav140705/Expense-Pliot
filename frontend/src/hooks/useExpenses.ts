import { useQuery } from "@tanstack/react-query";
import { getExpenses, type ExpenseFilters } from "../api/expense";

export function useExpenses(filters: ExpenseFilters = {}) {
  return useQuery({
    queryKey: ["expenses", filters],
    queryFn: () => getExpenses(filters),
  });
}
