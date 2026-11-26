import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createMerchantPreference, deleteMerchantPreference, getAIAnalysis,
  getMerchantPreferences, queueAIAnalysis, saveReceiptCorrections,
  updateMerchantPreference,
} from "../api/ai";

export function useReceiptAnalysis(receiptId: number) {
  return useQuery({
    queryKey: ["receipt-analysis", receiptId],
    queryFn: () => getAIAnalysis(receiptId),
    retry: false,
    refetchInterval: (query) => ["pending", "processing"].includes(query.state.data?.status ?? "") ? 2000 : false,
  });
}

export function useAnalyzeReceipt() {
  const client = useQueryClient();
  return useMutation({ mutationFn: queueAIAnalysis,
    onSuccess: async (data) => { await client.setQueryData(["receipt-analysis", data.receipt_id], data); },
  });
}

export function useSaveReceiptCorrections(receiptId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (fields: { merchant?: string; category?: string; save_preference?: boolean }) => saveReceiptCorrections(receiptId, fields),
    onSuccess: async (data) => {
      if (data) client.setQueryData(["receipt-analysis", receiptId], data);
      await Promise.all([client.invalidateQueries({ queryKey: ["merchant-preferences"] }), client.invalidateQueries({ queryKey: ["receipts"] })]);
    },
  });
}

export function useMerchantPreferences() {
  return useQuery({ queryKey: ["merchant-preferences"], queryFn: getMerchantPreferences });
}

export function useMerchantPreferenceMutations() {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: ["merchant-preferences"] });
  return {
    create: useMutation({ mutationFn: createMerchantPreference, onSuccess: refresh }),
    update: useMutation({ mutationFn: ({ id, data }: { id: number; data: Parameters<typeof updateMerchantPreference>[1] }) => updateMerchantPreference(id, data), onSuccess: refresh }),
    remove: useMutation({ mutationFn: deleteMerchantPreference, onSuccess: refresh }),
  };
}
