const styles: Record<string, string> = {
  completed: "bg-emerald-100 text-emerald-700",
  pending: "bg-slate-100 text-slate-700",
  running: "bg-blue-100 text-blue-700",
  needs_review: "bg-amber-100 text-amber-800",
  failed: "bg-red-100 text-red-700",
};

export default function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${styles[status] ?? "bg-slate-100 text-slate-700"}`}>
      {status.replace("_", " ")}
    </span>
  );
}
