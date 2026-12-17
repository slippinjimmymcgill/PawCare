export function DisclaimerBanner({ disclaimers }: { disclaimers: string[] }) {
  const items = disclaimers.length
    ? disclaimers
    : [
        "This is general information only, not a veterinary diagnosis. Always confirm with a veterinarian.",
      ];

  return (
    <aside
      role="note"
      aria-label="Important safety information"
      className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-amber-950"
    >
      <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.12em]">
        <span aria-hidden="true">ⓘ</span>
        Important — please read
      </p>
      <ul className="mt-2 space-y-1.5 text-sm leading-relaxed">
        {items.map((item, index) => (
          <li key={`${index}-${item.slice(0, 24)}`}>{item}</li>
        ))}
      </ul>
      <p className="mt-2 text-[11px] text-amber-800">
        This notice is part of the result and cannot be dismissed.
      </p>
    </aside>
  );
}
