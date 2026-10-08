"use client";

import { createContext, useContext, useState, useCallback, useEffect } from "react";

const AuthContext = createContext(null);
const SESSION_KEY = "trading_auth";
const SESSION_TTL = 60 * 60 * 1000; // 1 hour

function saveSession(pw) {
  try {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify({ pw, exp: Date.now() + SESSION_TTL }));
  } catch {}
}

function loadSession() {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const { pw, exp } = JSON.parse(raw);
    if (Date.now() > exp) {
      sessionStorage.removeItem(SESSION_KEY);
      return null;
    }
    return pw;
  } catch {
    return null;
  }
}

function clearSession() {
  try { sessionStorage.removeItem(SESSION_KEY); } catch {}
}

export function useAuth() {
  return useContext(AuthContext);
}

export default function PasswordGate({ children }) {
  const [password, setPassword] = useState("");
  const [authed, setAuthed] = useState(false);
  const [checking, setChecking] = useState(true);
  const [pw, setPw] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const saved = loadSession();
    if (saved) {
      fetch("/api/binance/signals?page=1&limit=1", {
        headers: { "x-password": saved },
      }).then((res) => {
        if (res.ok) {
          setPassword(saved);
          setAuthed(true);
        } else {
          clearSession();
        }
      }).catch(() => {
        clearSession();
      }).finally(() => {
        setChecking(false);
      });
    } else {
      setChecking(false);
    }
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await fetch("/api/binance/signals?page=1&limit=1", {
        headers: { "x-password": pw },
      });
      if (res.ok) {
        setPassword(pw);
        setAuthed(true);
        saveSession(pw);
      } else {
        setError("Invalid password");
        setPw("");
      }
    } catch {
      setError("Connection error");
    } finally {
      setLoading(false);
    }
  };

  const authFetch = useCallback(
    async (url, options = {}) => {
      const res = await fetch(url, {
        ...options,
        headers: { ...options.headers, "x-password": password },
      });
      if (res.status === 401) {
        setAuthed(false);
        setPassword("");
        clearSession();
        throw new Error("Unauthorized");
      }
      return res;
    },
    [password]
  );

  const logout = useCallback(() => {
    clearSession();
    setPassword("");
    setAuthed(false);
    setPw("");
  }, []);

  if (checking) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-[#050505]">
        <div className="w-6 h-6 border-2 border-white/20 border-t-[#ff1a1a] rounded-full animate-spin" />
      </div>
    );
  }

  if (!authed) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-[var(--bg-page)] px-4 py-8">
        <form onSubmit={handleSubmit} className="bg-[var(--bg-card)] p-8 sm:p-10 rounded-2xl shadow-2xl w-full max-w-md border border-white/10">
          {/* Logo */}
          <div className="flex justify-center mb-5">
            <div className="h-16 w-16 overflow-hidden rounded-2xl shadow-lg">
              <img src="/brand-mark.svg" alt="Acme Market Desk" className="h-full w-full object-contain" />
            </div>
          </div>

          <div className="text-center mb-6">
            <h1 className="mt-4 text-2xl font-bold font-display text-white">Acme Market Desk</h1>
            <p className="text-xs font-mono font-semibold tracking-[0.18em] uppercase mt-1 text-amber-300">Gold · ZEC · Practice</p>
            <p className="text-white/60 text-base font-body mt-4">A private workspace for market research and paper trading.</p>
          </div>

          <input
            type="password"
            value={pw}
            onChange={(e) => setPw(e.target.value)}
            placeholder="Local dashboard password"
            aria-label="Local dashboard password"
            className="w-full px-4 py-3.5 bg-[var(--bg-secondary)] border border-white/15 rounded-xl mb-4 mt-5 focus:outline-none focus:border-amber-300/70 transition text-white font-body placeholder-white/40"
            autoFocus
          />
          {error && <p className="text-red-400 text-sm mb-3">{error}</p>}
          <button
            type="submit"
            disabled={loading || !pw}
            className="w-full py-3.5 rounded-xl font-semibold font-display transition text-[#111923] bg-amber-300 hover:bg-amber-200 disabled:opacity-50"
          >
            {loading ? "Checking..." : "Enter"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <AuthContext.Provider value={{ password, authFetch, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
