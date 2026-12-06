import { STATUS_LABEL, STATUS_TONE, type UnifiedStatus } from "@/lib/status";

const TONE_CLASS: Record<string, string> = {
  info: "bg-gray-100 text-gray-600",
  active: "bg-blue-100 text-blue-700",
  ok: "bg-green-100 text-green-700",
  bad: "bg-red-100 text-red-700",
  warn: "bg-amber-100 text-amber-700",
};

export function StatusBadge({ status }: { status: UnifiedStatus }) {
  const tone = STATUS_TONE[status];
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE_CLASS[tone]}`}
    >
      {["running", "submitting"].includes(status) && (
        <span className="mr-1 inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-current" aria-hidden />
      )}
      {STATUS_LABEL[status]}
    </span>
  );
}
