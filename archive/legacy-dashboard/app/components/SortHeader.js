"use client";

export default function SortHeader({ label, field, sortBy, sortDir, onSort, tooltip }) {
  const active = sortBy === field;
  return (
    <th
      className="px-4 py-3 cursor-pointer select-none hover:text-[#ff1a1a] transition"
      onClick={() => onSort(field)}
      title={tooltip}
    >
      <div className="flex items-center gap-1">
        {label}
        {tooltip && <span className="text-white/40 text-[9px] font-normal">ⓘ</span>}
        <span className={`text-xs ${active ? "text-[#ff1a1a]" : ""}`}>
          {active ? (sortDir === "asc" ? "\u25B2" : "\u25BC") : "\u25B4\u25BE"}
        </span>
      </div>
    </th>
  );
}
