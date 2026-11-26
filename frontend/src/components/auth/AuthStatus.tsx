export default function AuthStatus() {
  return (
    <main className="grid min-h-screen place-items-center bg-slate-50 px-4" aria-live="polite">
      <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-6 py-5 shadow-sm">
        <span className="size-5 animate-spin rounded-full border-2 border-blue-600 border-t-transparent" aria-hidden="true" />
        <span className="text-sm font-medium text-slate-700">Restoring your secure session…</span>
      </div>
    </main>
  );
}
