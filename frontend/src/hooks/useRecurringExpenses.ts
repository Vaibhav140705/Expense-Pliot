import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  confirmRecurringExpense,
  deactivateRecurringExpense,
  detectRecurringExpenses,
  dismissRecurringExpense,
  getRecurringExpenses,
  updateRecurringExpense,
  type RecurrenceInterval,
} from "../api/recurringExpenses";

const queryKey = ["recurring-expenses"] as const;

export function useRecurringExpenses() {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey });
  const query = useQuery({ queryKey, queryFn: getRecurringExpenses, staleTime: 30_000 });
  const detect = useMutation({ mutationFn: detectRecurringExpenses, onSuccess: refresh });
  const confirm = useMutation({ mutationFn: ({ id, interval, expected_amount }: { id: number; interval: RecurrenceInterval; expected_amount: string }) => confirmRecurringExpense(id, { interval, expected_amount }), onSuccess: refresh });
  const dismiss = useMutation({ mutationFn: dismissRecurringExpense, onSuccess: refresh });
  const update = useMutation({ mutationFn: ({ id, interval, expected_amount }: { id: number; interval: RecurrenceInterval; expected_amount: string }) => updateRecurringExpense(id, { interval, expected_amount }), onSuccess: refresh });
  const deactivate = useMutation({ mutationFn: deactivateRecurringExpense, onSuccess: refresh });
  return { query, detect, confirm, dismiss, update, deactivate };
}
