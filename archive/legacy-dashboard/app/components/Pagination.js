"use client";

export default function Pagination({ page, totalPages, onPageChange }) {
  if (totalPages <= 1) return null;

  const pages = [];
  const maxVisible = 5;
  let start = Math.max(1, page - Math.floor(maxVisible / 2));
  let end = Math.min(totalPages, start + maxVisible - 1);
  if (end - start + 1 < maxVisible) {
    start = Math.max(1, end - maxVisible + 1);
  }

  for (let i = start; i <= end; i++) {
    pages.push(i);
  }

  return (
    <div className="flex items-center justify-center gap-1.5 mt-6">
      <button
        onClick={() => onPageChange(page - 1)}
        disabled={page === 1}
        className="px-3 py-1.5 bg-[var(--bg-card)] border border-white/10 rounded-lg text-sm font-mono disabled:opacity-30 hover:bg-white/[0.04] transition"
      >
        Prev
      </button>

      {start > 1 && (
        <>
          <button
            onClick={() => onPageChange(1)}
            className="px-3 py-1.5 bg-[var(--bg-card)] border border-white/10 rounded-lg text-sm font-mono hover:bg-white/[0.04] transition"
          >
            1
          </button>
          {start > 2 && <span className="px-1 text-white/40">...</span>}
        </>
      )}

      {pages.map((p) => (
        <button
          key={p}
          onClick={() => onPageChange(p)}
          className={`px-3 py-1.5 rounded-lg text-sm font-mono transition ${
            p === page
              ? "bg-[#ff1a1a] text-white border border-[#ff1a1a]"
              : "bg-[var(--bg-card)] border border-white/10 hover:bg-white/[0.04]"
          }`}
        >
          {p}
        </button>
      ))}

      {end < totalPages && (
        <>
          {end < totalPages - 1 && <span className="px-1 text-white/40">...</span>}
          <button
            onClick={() => onPageChange(totalPages)}
            className="px-3 py-1.5 bg-[var(--bg-card)] border border-white/10 rounded-lg text-sm font-mono hover:bg-white/[0.04] transition"
          >
            {totalPages}
          </button>
        </>
      )}

      <button
        onClick={() => onPageChange(page + 1)}
        disabled={page === totalPages}
        className="px-3 py-1.5 bg-[var(--bg-card)] border border-white/10 rounded-lg text-sm font-mono disabled:opacity-30 hover:bg-white/[0.04] transition"
      >
        Next
      </button>
    </div>
  );
}
