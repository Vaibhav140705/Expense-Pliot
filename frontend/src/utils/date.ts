export function formatDate(date: string) {
  const [year, month, day] = date.split("-").map(Number);
  const parsed = year && month && day ? new Date(year, month - 1, day) : new Date(date);
  if (!Number.isFinite(parsed.getTime())) return date;
  return parsed.toLocaleDateString(undefined, {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}
