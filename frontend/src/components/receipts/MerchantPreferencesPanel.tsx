import { useState } from "react";
import toast from "react-hot-toast";
import { EXPENSE_CATEGORIES, type MerchantPreference } from "../../api/ai";
import { useMerchantPreferenceMutations, useMerchantPreferences } from "../../hooks/useAI";

function PreferenceForm({ initial, onSave, onCancel, busy }: {
  initial?: Pick<MerchantPreference, "alias" | "normalized_merchant" | "category">;
  onSave: (values: { alias: string; normalized_merchant: string; category: string }) => void;
  onCancel?: () => void;
  busy: boolean;
}) {
  const [alias, setAlias] = useState(initial?.alias ?? "");
  const [normalized, setNormalized] = useState(initial?.normalized_merchant ?? "");
  const [category, setCategory] = useState(initial?.category ?? "");
  return <form className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={(event) => { event.preventDefault(); if (alias.trim() && normalized.trim() && category) onSave({ alias: alias.trim(), normalized_merchant: normalized.trim(), category }); }}>
    <label className="text-sm font-medium text-slate-700">Receipt merchant alias<input required maxLength={255} value={alias} onChange={(event) => setAlias(event.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2" /></label>
    <label className="text-sm font-medium text-slate-700">Preferred merchant<input required maxLength={255} value={normalized} onChange={(event) => setNormalized(event.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2" /></label>
    <label className="text-sm font-medium text-slate-700">Category<select required value={category} onChange={(event) => setCategory(event.target.value)} className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2"><option value="">Choose category</option>{EXPENSE_CATEGORIES.map((value) => <option key={value}>{value}</option>)}</select></label>
    <div className="flex items-end gap-2"><button type="submit" disabled={busy} className="rounded-lg bg-blue-700 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">Save mapping</button>{onCancel && <button type="button" onClick={onCancel} className="rounded-lg border px-3 py-2 text-sm">Cancel</button>}</div>
  </form>;
}

export function MerchantPreferencesPanel() {
  const query = useMerchantPreferences();
  const mutations = useMerchantPreferenceMutations();
  const [editingId, setEditingId] = useState<number | null>(null);
  const busy = mutations.create.isPending || mutations.update.isPending || mutations.remove.isPending;
  return <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5" aria-labelledby="merchant-preferences-title">
    <div><h2 id="merchant-preferences-title" className="text-lg font-semibold text-slate-900">Merchant preferences</h2><p className="mt-1 text-sm text-slate-600">These mappings apply only to your account and take precedence over automated suggestions.</p></div>
    <PreferenceForm busy={busy} onSave={(values) => { mutations.create.mutate(values, { onSuccess: () => toast.success("Merchant mapping saved."), onError: () => toast.error("Mapping could not be saved.") }); }} />
    {query.isLoading && <p className="text-sm text-slate-600">Loading saved preferences…</p>}
    {query.isError && <p role="alert" className="text-sm text-red-700">Merchant preferences could not be loaded.</p>}
    {query.data?.length === 0 && <p className="text-sm text-slate-600">No personal merchant mappings yet.</p>}
    <ul className="divide-y divide-slate-100">
      {query.data?.map((preference) => <li key={preference.id} className="py-3">
        {editingId === preference.id ? <PreferenceForm initial={preference} busy={busy} onCancel={() => setEditingId(null)} onSave={(values) => mutations.update.mutate({ id: preference.id, data: values }, { onSuccess: () => { setEditingId(null); toast.success("Merchant mapping updated."); }, onError: () => toast.error("Mapping could not be updated.") })} /> : <div className="flex flex-wrap items-center justify-between gap-2 text-sm"><p><span className="font-medium">{preference.alias}</span> → {preference.normalized_merchant} <span className="text-slate-500">· {preference.category}</span></p><div className="flex gap-2"><button type="button" onClick={() => setEditingId(preference.id)} className="rounded border px-3 py-1.5 focus-visible:outline-2 focus-visible:outline-blue-700">Edit</button><button type="button" onClick={() => mutations.remove.mutate(preference.id, { onSuccess: () => toast.success("Merchant mapping removed."), onError: () => toast.error("Mapping could not be removed.") })} disabled={busy} className="rounded border border-red-200 px-3 py-1.5 text-red-700 focus-visible:outline-2 focus-visible:outline-red-700 disabled:opacity-50">Remove</button></div></div>}
      </li>)}
    </ul>
  </section>;
}
