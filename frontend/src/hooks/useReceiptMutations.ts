import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getReceipts, reviewReceipt, retryReceipt, uploadReceipt, type ReceiptReviewFields } from "../api/receipt";

export function useReceipts() {
  return useQuery({ queryKey: ["receipts"], queryFn: getReceipts, refetchInterval: (query) => query.state.data?.some((receipt) => ["pending", "queued", "processing"].includes(receipt.processing_status)) ? 3000 : false });
}

export function useUploadReceipt() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadReceipt(file, crypto.randomUUID()),
    onSuccess: async () => { await client.invalidateQueries({ queryKey: ["receipts"] }); },
  });
}

export function useRetryReceipt() {
  const client = useQueryClient();
  return useMutation({ mutationFn: retryReceipt, onSuccess: async () => { await client.invalidateQueries({ queryKey: ["receipts"] }); } });
}

export function useReviewReceipt() {
  const client = useQueryClient();
  return useMutation({ mutationFn: ({ id, fields }: { id: number; fields: ReceiptReviewFields }) => reviewReceipt(id, fields), onSuccess: async () => { await client.invalidateQueries({ queryKey: ["receipts"] }); } });
}
