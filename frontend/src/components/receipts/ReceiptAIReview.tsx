import { useState } from "react";
import toast from "react-hot-toast";
import { EXPENSE_CATEGORIES } from "../../api/ai";
import type { Receipt } from "../../api/receipt";
import { useAnalyzeReceipt, useReceiptAnalysis, useSaveReceiptCorrections } from "../../hooks/useAI";

export function ReceiptAIReview({ receipt }: { receipt: Receipt }) {
  const query = useReceiptAnalysis(receipt.id);
  const analyze = useAnalyzeReceipt();
  const save = useSaveReceiptCorrections(receipt.id);
  const [merchantDraft, setMerchantDraft] = useState<string | undefined>();
  const [categoryDraft, setCategoryDraft] = useState<string | undefined>();
  const analysis = query.data;
  const merchant = merchantDraft ?? receipt.corrected_fields?.merchant ?? analysis?.normalized_merchant ?? receipt.extracted_fields?.merchant ?? "";
  const category = categoryDraft ?? receipt.corrected_fields?.category ?? analysis?.suggested_category ?? "";

  const missing = query.isError && (query.error as { response?: { status?: number } })?.response?.status === 404;
  const canAnalyze = ["completed", "review_required"].includes(receipt.processing_status);

  async function runAnalysis() {
    try { await analyze.mutateAsync(receipt.id); } catch { toast.error("Analysis could not be queued. It will remain available for manual review."); }
  }

  async function saveCorrections() {
    const corrections: { merchant?: string; category?: string } = {};
    if (merchant.trim()) corrections.merchant = merchant.trim();
    if (category) corrections.category = category;
    try { await save.mutateAsync(corrections); toast.success("Your review was saved and can guide future receipts."); }
    catch { toast.error("Your review could not be saved."); }
  }

  return <section className="mt-5 rounded-lg border border-indigo-100 bg-indigo-50/60 p-4" aria-labelledby={`ai-title-${receipt.id}`}>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h4 id={`ai-title-${receipt.id}`} className="font-semibold text-slate-900">AI categorization</h4>
        <p className="mt-1 text-sm text-slate-600" role="status">
          {analysis?.status === "pending" || analysis?.status === "processing" ? "Analysis processing" : analysis?.status === "unavailable" ? "AI is unavailable; review the receipt manually" : analysis?.status === "failed" ? "Analysis failed; OCR data is still available for manual review" : analysis?.status === "reviewed" ? "Your correction is saved" : analysis?.status === "completed" ? "Suggestion ready for your review" : "Not analyzed"}
        </p>
      {query.isError && !missing && <p role="alert" className="mt-1 text-sm text-red-700">AI analysis status could not be loaded.</p>}
      </div>
      {canAnalyze && (!analysis || missing || ["unavailable", "failed"].includes(analysis.status)) && <button type="button" onClick={() => void runAnalysis()} disabled={analyze.isPending} className="rounded-lg border border-indigo-300 bg-white px-3 py-2 text-sm font-medium text-indigo-800 focus-visible:outline-2 focus-visible:outline-indigo-700 disabled:opacity-50">{analysis ? "Try analysis again" : "Analyze receipt"}</button>}
    </div>
    {analysis?.suggested_category && <div className="mt-3 rounded-md bg-white p-3 text-sm">
      <p><span className="font-medium">Suggested category:</span> {analysis.suggested_category}</p>
      {analysis.normalized_merchant && <p className="mt-1"><span className="font-medium">Normalized merchant:</span> {analysis.normalized_merchant}</p>}
      {analysis.confidence !== null && <p className="mt-1"><span className="font-medium">Confidence:</span> {analysis.confidence}%{analysis.review_recommended ? " · review recommended" : " · still requires your approval"}</p>}
      {analysis.explanation && <p className="mt-1 text-slate-600">{analysis.explanation}</p>}
      {analysis.decision_source && <p className="mt-1 text-xs text-slate-500">Source: {analysis.decision_source.replaceAll("_", " ")}</p>}
    </div>}
    {canAnalyze && <div className="mt-3 grid gap-3 sm:grid-cols-2">
      <label className="text-sm font-medium text-slate-700">Merchant correction<input value={merchant} onChange={(event) => setMerchantDraft(event.target.value)} maxLength={255} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 focus-visible:outline-2 focus-visible:outline-indigo-700" /></label>
      <label className="text-sm font-medium text-slate-700">Review category<select value={category} onChange={(event) => setCategoryDraft(event.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 focus-visible:outline-2 focus-visible:outline-indigo-700"><option value="">Choose category</option>{EXPENSE_CATEGORIES.map((item) => <option key={item} value={item}>{item}</option>)}</select></label>
    </div>}
    {canAnalyze && <button type="button" onClick={() => void saveCorrections()} disabled={save.isPending || (!merchant.trim() && !category)} className="mt-3 rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-700 disabled:opacity-50">Save correction</button>}
  </section>;
}
