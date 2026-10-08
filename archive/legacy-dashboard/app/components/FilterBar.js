"use client";

import { useState, useRef, useEffect } from "react";

const inputClass =
  "px-3 py-2 bg-[var(--bg-secondary)] border border-white/15 rounded-lg text-sm font-body focus:outline-none focus:border-white/50 transition text-white/80";

export default function FilterBar({ filters, values, onChange, total, columns, hiddenColumns, onToggleColumn }) {
  const [colMenuOpen, setColMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    function handleClick(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setColMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  return (
    <div className="flex flex-wrap items-center gap-3 mb-6">
      {filters.map((f) => {
        if (f.type === "search") {
          return (
            <input
              key={f.key}
              type="text"
              placeholder={f.placeholder || "Search..."}
              value={values[f.key] || ""}
              onChange={(e) => onChange(f.key, e.target.value)}
              className={`${inputClass} w-48`}
            />
          );
        }
        if (f.type === "select") {
          return (
            <select
              key={f.key}
              value={values[f.key] || ""}
              onChange={(e) => onChange(f.key, e.target.value)}
              className={inputClass}
            >
              <option value="">{f.placeholder || "All"}</option>
              {(f.options || []).map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          );
        }
        return null;
      })}

      <select
        value={values.limit || 20}
        onChange={(e) => onChange("limit", parseInt(e.target.value))}
        className={inputClass}
      >
        <option value="10">10 / page</option>
        <option value="20">20 / page</option>
        <option value="50">50 / page</option>
      </select>

      {columns && onToggleColumn && (
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setColMenuOpen(!colMenuOpen)}
            className={`${inputClass} cursor-pointer flex items-center gap-1.5`}
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9.594 3.94c.09-.542.56-.94 1.11-.94h2.593c.55 0 1.02.398 1.11.94l.213 1.281c.063.374.313.686.645.87.074.04.147.083.22.127.325.196.72.257 1.075.124l1.217-.456a1.125 1.125 0 011.37.49l1.296 2.247a1.125 1.125 0 01-.26 1.431l-1.003.827c-.293.241-.438.613-.43.992a7.723 7.723 0 010 .255c-.008.378.137.75.43.991l1.004.827c.424.35.534.955.26 1.43l-1.298 2.247a1.125 1.125 0 01-1.369.491l-1.217-.456c-.355-.133-.75-.072-1.076.124a6.47 6.47 0 01-.22.128c-.331.183-.581.495-.644.869l-.213 1.281c-.09.543-.56.94-1.11.94h-2.594c-.55 0-1.019-.398-1.11-.94l-.213-1.281c-.062-.374-.312-.686-.644-.87a6.52 6.52 0 01-.22-.127c-.325-.196-.72-.257-1.076-.124l-1.217.456a1.125 1.125 0 01-1.369-.49l-1.297-2.247a1.125 1.125 0 01.26-1.431l1.004-.827c.292-.24.437-.613.43-.991a6.932 6.932 0 010-.255c.007-.38-.138-.751-.43-.992l-1.004-.827a1.125 1.125 0 01-.26-1.43l1.297-2.247a1.125 1.125 0 011.37-.491l1.216.456c.356.133.751.072 1.076-.124.072-.044.146-.086.22-.128.332-.183.582-.495.644-.869l.214-1.28z" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            <span className="hidden sm:inline font-mono text-xs tracking-wide uppercase">Columns</span>
          </button>

          {colMenuOpen && (
            <div className="absolute top-full mt-1 right-0 bg-[var(--bg-card)] border border-white/15 rounded-lg shadow-xl py-2 z-50 min-w-[180px]">
              {columns.map((col) => (
                <label
                  key={col.key}
                  className="flex items-center gap-2 px-3 py-1.5 hover:bg-white/[0.04] cursor-pointer text-sm font-body"
                >
                  <input
                    type="checkbox"
                    checked={!hiddenColumns.has(col.key)}
                    onChange={() => onToggleColumn(col.key)}
                    className="rounded border-white/20 bg-[var(--bg-secondary)] text-[#ff1a1a] focus:ring-[#ff1a1a]"
                  />
                  <span className="text-white/80">{col.label}</span>
                </label>
              ))}
            </div>
          )}
        </div>
      )}

      <span className="text-sm text-white/40 font-mono ml-auto">
        {total} signal{total !== 1 ? "s" : ""}
      </span>
    </div>
  );
}
