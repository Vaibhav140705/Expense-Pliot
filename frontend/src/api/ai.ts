import api from "./client";

export const EXPENSE_CATEGORIES = [
  "Advertising", "Bank Fees", "Contractors", "Equipment", "Insurance",
  "Meals", "Office Supplies", "Professional Services", "Rent", "Shipping",
  "Software", "Taxes & Licenses", "Travel", "Utilities", "Other",
] as const;

export interface AIAnalysis {
  id: number;
  receipt_id: number;
  status: "pending" | "processing" | "completed" | "reviewed" | "unavailable" | "failed";
  suggested_category: string | null;
  confidence: number | null;
  normalized_merchant: string | null;
  explanation: string | null;
  relevant_signals: string[] | null;
  provider: string | null;
  model: string | null;
  decision_source: string | null;
  review_recommended: boolean | null;
  created_at: string;
  updated_at: string;
  reviewed_at: string | null;
}

export interface MerchantPreference {
  id: number;
  alias: string;
  normalized_merchant: string;
  category: string;
  created_at: string;
  updated_at: string;
}

export const getAIAnalysis = async (id: number): Promise<AIAnalysis> => (await api.get<AIAnalysis>(`/receipts/${id}/analysis`)).data;
export const queueAIAnalysis = async (id: number): Promise<AIAnalysis> => (await api.post<AIAnalysis>(`/receipts/${id}/analyze`)).data;
export const saveReceiptCorrections = async (id: number, fields: { merchant?: string; category?: string; save_preference?: boolean }): Promise<AIAnalysis | null> => (await api.patch<AIAnalysis | null>(`/receipts/${id}/corrections`, fields)).data;
export const getMerchantPreferences = async (): Promise<MerchantPreference[]> => (await api.get<MerchantPreference[]>("/merchant-preferences")).data;
export const createMerchantPreference = async (data: Pick<MerchantPreference, "alias" | "normalized_merchant" | "category">): Promise<MerchantPreference> => (await api.post<MerchantPreference>("/merchant-preferences", data)).data;
export const updateMerchantPreference = async (id: number, data: Pick<MerchantPreference, "alias" | "normalized_merchant" | "category">): Promise<MerchantPreference> => (await api.patch<MerchantPreference>(`/merchant-preferences/${id}`, data)).data;
export const deleteMerchantPreference = async (id: number): Promise<void> => { await api.delete(`/merchant-preferences/${id}`); };
