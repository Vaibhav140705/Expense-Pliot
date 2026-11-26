import { useState } from "react";
import toast from "react-hot-toast";
import { associateReceipt, getReceiptFile } from "../../api/receipt";
import ReceiptUploader from "../../components/receipts/ReceiptUploader";
import { useExpenses } from "../../hooks/useExpenses";
import { useReceipts, useRetryReceipt, useReviewReceipt } from "../../hooks/useReceiptMutations";
import { ReceiptAIReview } from "../../components/receipts/ReceiptAIReview";
import { MerchantPreferencesPanel } from "../../components/receipts/MerchantPreferencesPanel";
import { currencyCodes } from "../../constants/currencyCodes";

function Receipts() {
  const { data: receipts = [], isLoading, isError, refetch } = useReceipts();
  const { data: expenses } = useExpenses({ limit: 100 });
  const retry = useRetryReceipt();
  const review = useReviewReceipt();
  const [drafts, setDrafts] = useState<Record<number, Record<string, string | boolean>>>({});

  async function openFile(id: number) {
    try {
      const blob = await getReceiptFile(id);
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch {
      toast.error("Receipt file could not be opened.");
    }
  }

  async function saveReview(id: number) {
    const fields = drafts[id] ?? {};
    const updates = Object.fromEntries(Object.entries(fields).filter(([, value]) => typeof value === "boolean" || value.trim()));
    if (!Object.keys(updates).length) return;
    try {
      await review.mutateAsync({ id, fields: updates });
      toast.success("Receipt corrections saved.");
    } catch {
      toast.error("Corrections could not be saved.");
    }
  }

  return (
    <section className="space-y-7">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Receipt intelligence</p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Receipts</h1>
        <p className="mt-2 max-w-2xl text-sm text-slate-600">Upload a receipt, follow background OCR, and review extracted values before using them in your books.</p>
      </header>
      <ReceiptUploader />
      <MerchantPreferencesPanel />
      <div className="space-y-4" aria-live="polite">
        <div className="flex items-center justify-between"><h2 className="text-xl font-semibold text-slate-900">Your receipts</h2><button type="button" onClick={() => void refetch()} className="rounded-lg px-3 py-2 text-sm font-medium text-blue-700 hover:bg-blue-50 focus-visible:outline-2 focus-visible:outline-blue-700">Refresh</button></div>
        {isLoading && <p className="rounded-xl bg-white p-5 text-sm text-slate-600">Loading receipts…</p>}
        {isError && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-800">Receipts could not be loaded.</p>}
        {!isLoading && !isError && receipts.length === 0 && <p className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">No receipts yet. Upload a PNG to get started.</p>}
        {receipts.map((receipt) => {
          const fields = { ...(receipt.extracted_fields ?? {}), ...(receipt.corrected_fields ?? {}) };
          return <article key={receipt.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div><h3 className="font-semibold text-slate-950">{receipt.filename}</h3><p className="mt-1 text-sm text-slate-600">{new Date(receipt.created_at).toLocaleString()} · <span className="capitalize">{receipt.processing_status.replaceAll("_", " ")}</span></p>
                {receipt.duplicate_of_id && <p role="status" className="mt-2 text-sm font-medium text-amber-800">Possible duplicate of receipt #{receipt.duplicate_of_id}; check before using it.</p>}
                {receipt.last_error_code && <p role="alert" className="mt-2 text-sm text-red-700">Processing failed ({receipt.last_error_code}).</p>}
              </div>
              <div className="flex flex-wrap gap-2"><button type="button" onClick={() => void openFile(receipt.id)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-blue-700">View file</button>{receipt.processing_status === "failed" && <button type="button" disabled={retry.isPending} onClick={() => retry.mutate(receipt.id)} className="rounded-lg bg-blue-700 px-3 py-2 text-sm font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:opacity-50">Retry OCR</button>}</div>
            </div>
            {receipt.duplicate_of_id && <label className="mt-4 flex items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={drafts[receipt.id]?.keep_as_separate === true} onChange={(event) => setDrafts((current) => ({ ...current, [receipt.id]: { ...current[receipt.id], keep_as_separate: event.target.checked } }))} className="size-4 rounded border-slate-300 text-blue-700 focus:ring-blue-700" />I verified this is a separate receipt.</label>}
            {receipt.ocr_text && <details className="mt-4"><summary className="cursor-pointer text-sm font-medium text-slate-700">Show original OCR text</summary><pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-xs text-slate-700">{receipt.ocr_text}</pre></details>}
            {receipt.extracted_fields && <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{(["merchant", "date", "subtotal", "tax", "total"] as const).map((field) => <label key={field} className="text-sm font-medium capitalize text-slate-700">{field}<input value={typeof drafts[receipt.id]?.[field] === "string" ? drafts[receipt.id][field] as string : String(fields[field] ?? "")} onChange={(event) => setDrafts((current) => ({ ...current, [receipt.id]: { ...current[receipt.id], [field]: event.target.value } }))} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-slate-900 focus:border-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-700/20" aria-label={`Review ${field}`} />{receipt.field_confidence?.[field] !== undefined && <span className="mt-1 block text-xs font-normal text-slate-500">OCR confidence: {Math.round(receipt.field_confidence[field] * 100)}%</span>}</label>)}<label className="text-sm font-medium text-slate-700">Confirmed currency<select value={typeof drafts[receipt.id]?.currency === "string" ? drafts[receipt.id].currency as string : String(receipt.corrected_fields?.currency ?? "")} onChange={(event) => setDrafts((current) => ({ ...current, [receipt.id]: { ...current[receipt.id], currency: event.target.value } }))} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 focus:border-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-700/20" aria-label="Confirm receipt currency"><option value="">Not confirmed</option>{currencyCodes.map((code) => <option key={code} value={code}>{code}</option>)}</select><span className="mt-1 block text-xs font-normal text-slate-500">OCR currency evidence: {String(receipt.extracted_fields.currency ?? "not detected")}. Select a code only after confirming it.</span></label></div>}
            {(receipt.extracted_fields || receipt.duplicate_of_id) && <button type="button" onClick={() => void saveReview(receipt.id)} disabled={review.isPending} className="mt-4 rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700 disabled:opacity-50">Save review</button>}
            {receipt.extracted_fields && <ReceiptAIReview receipt={receipt} />}
            {expenses?.items.length && !receipt.expense_id ? <div className="mt-4 flex flex-wrap items-center gap-2"><label htmlFor={`expense-${receipt.id}`} className="text-sm font-medium text-slate-700">Link to expense</label><select id={`expense-${receipt.id}`} defaultValue="" onChange={(event) => { const expenseId = Number(event.target.value); if (expenseId) void associateReceipt(receipt.id, expenseId).then(() => refetch()).catch(() => toast.error("Receipt could not be linked.")); }} className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"><option value="">Choose an expense</option>{expenses.items.map((expense) => <option key={expense.id} value={expense.id}>{expense.merchant} · {expense.expense_date} · {expense.amount} {expense.currency_code ?? "Unknown currency"}</option>)}</select></div> : receipt.expense_id ? <p className="mt-4 text-sm text-slate-600">Linked to expense #{receipt.expense_id}.</p> : null}
          </article>;
        })}
      </div>
    </section>
  );
}

export default Receipts;
