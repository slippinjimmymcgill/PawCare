import type { UrgencyLevel } from "@/lib/types";

const URGENCY_META: Record<
  UrgencyLevel,
  { label: string; icon: string; className: string }
> = {
  home_care: {
    label: "Home care",
    icon: "🏠",
    className: "bg-teal-100 text-teal-800 ring-teal-200",
  },
  routine: {
    label: "Routine",
    icon: "📅",
    className: "bg-sky-100 text-sky-800 ring-sky-200",
  },
  urgent: {
    label: "Urgent",
    icon: "⚠️",
    className: "bg-amber-100 text-amber-900 ring-amber-200",
  },
  emergency: {
    label: "Emergency",
    icon: "🚨",
    className: "bg-rose-100 text-rose-900 ring-rose-300",
  },
};

export function UrgencyBadge({
  urgency,
  large = false,
}: {
  urgency: UrgencyLevel | string;
  large?: boolean;
}) {
  const meta = URGENCY_META[urgency as UrgencyLevel] ?? {
    label: urgency.replaceAll("_", " "),
    icon: "ℹ️",
    className: "bg-slate-100 text-slate-700 ring-slate-200",
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-bold uppercase tracking-wide ring-1 ${meta.className} ${
        large ? "px-4 py-2 text-sm" : "px-2 py-0.5 text-[10px]"
      }`}
      aria-label={`Urgency: ${meta.label}`}
    >
      <span aria-hidden="true">{meta.icon}</span>
      <span>{meta.label}</span>
    </span>
  );
}
