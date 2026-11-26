import api from "./client";

export interface Receipt {
  id: number;
  filename: string;
  processing_status: "pending" | "queued" | "processing" | "completed" | "review_required" | "failed";
  created_at: string;
  ocr_text: string | null;
  ocr_provider: string | null;
  ocr_provider_version: string | null;
  extracted_fields: Record<string, string | null> | null;
  corrected_fields: Record<string, string | null> | null;
  field_confidence: Record<string, number> | null;
  duplicate_of_id: number | null;
  expense_id: number | null;
  last_error_code: string | null;
}

export const uploadReceipt = async (
  file: File,
  idempotencyKey: string,
): Promise<Receipt> => {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post(
    "/receipts/upload",
    formData,
    {
      headers: {
        "Idempotency-Key": idempotencyKey,
      },
    },
  );

  return response.data as Receipt;
};

export const getReceipts = async (): Promise<Receipt[]> => (await api.get<Receipt[]>("/receipts")).data;
export const retryReceipt = async (id: number): Promise<Receipt> => (await api.post<Receipt>(`/receipts/${id}/retry`)).data;
export type ReceiptReviewFields = Partial<Record<"merchant" | "date" | "subtotal" | "tax" | "total" | "currency", string>> & { keep_as_separate?: boolean };
export const reviewReceipt = async (id: number, fields: ReceiptReviewFields): Promise<Receipt> => (await api.patch<Receipt>(`/receipts/${id}/review`, fields)).data;
export const associateReceipt = async (id: number, expenseId: number): Promise<Receipt> => (await api.post<Receipt>(`/receipts/${id}/associate`, { expense_id: expenseId })).data;
export const getReceiptFile = async (id: number): Promise<Blob> => (await api.get(`/receipts/${id}/file`, { responseType: "blob" })).data as Blob;
