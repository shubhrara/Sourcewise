/**
 * Browser-local evaluation history.
 *
 * Render's free instance has no persistent disk, so the server's SQLite
 * history disappears whenever the instance restarts. This module keeps a small
 * summary of each completed evaluation in `localStorage` instead.
 *
 * Scope and safety:
 *  - Browser-local only. Nothing is uploaded, synced or shared across devices.
 *  - Summaries only: workflow, title, a short detail line and two or three
 *    metrics. Request payloads, uploaded documents and API keys are never
 *    stored.
 *  - Imported JSON is validated and normalised to the same shape, so an import
 *    cannot inject extra fields into storage.
 */

export interface LocalHistoryEntry {
  id: string;
  saved_at: string;
  workflow: string;
  title: string;
  detail: string;
  execution_path?: string;
  metrics?: Record<string, string | number>;
}

export type LocalHistoryInput = Omit<LocalHistoryEntry, "id" | "saved_at"> & {
  id?: string;
  saved_at?: string;
};

export const LOCAL_HISTORY_KEY = "sourcewise.evaluation-history.v1";
export const LOCAL_HISTORY_EVENT = "sourcewise:local-history-changed";
const MAX_ENTRIES = 50;

function getStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    // Private-mode or blocked storage: history is optional, so degrade quietly.
    return null;
  }
}

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `local-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function cleanMetrics(
  metrics: unknown,
): Record<string, string | number> | undefined {
  if (!metrics || typeof metrics !== "object" || Array.isArray(metrics)) {
    return undefined;
  }
  const cleaned: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(metrics as Record<string, unknown>)) {
    if (
      (typeof value === "number" && Number.isFinite(value)) ||
      typeof value === "string"
    ) {
      cleaned[key] = value;
    }
  }
  return Object.keys(cleaned).length > 0 ? cleaned : undefined;
}

function normaliseEntry(raw: unknown): LocalHistoryEntry | null {
  if (!raw || typeof raw !== "object") return null;
  const candidate = raw as Record<string, unknown>;
  if (
    typeof candidate.workflow !== "string" ||
    typeof candidate.title !== "string" ||
    typeof candidate.detail !== "string"
  ) {
    return null;
  }
  const saved = typeof candidate.saved_at === "string" ? candidate.saved_at : "";
  const savedAt = Number.isNaN(Date.parse(saved))
    ? new Date().toISOString()
    : saved;
  return {
    id: typeof candidate.id === "string" && candidate.id ? candidate.id : newId(),
    saved_at: savedAt,
    workflow: candidate.workflow.slice(0, 80),
    title: candidate.title.slice(0, 200),
    detail: candidate.detail.slice(0, 400),
    execution_path:
      typeof candidate.execution_path === "string"
        ? candidate.execution_path.slice(0, 40)
        : undefined,
    metrics: cleanMetrics(candidate.metrics),
  };
}

function notify(): void {
  try {
    window.dispatchEvent(new Event(LOCAL_HISTORY_EVENT));
  } catch {
    // A missing window (SSR/test) is not an error for a convenience feature.
  }
}

function persist(entries: LocalHistoryEntry[]): LocalHistoryEntry[] {
  const trimmed = entries
    .sort((a, b) => Date.parse(b.saved_at) - Date.parse(a.saved_at))
    .slice(0, MAX_ENTRIES);
  const storage = getStorage();
  try {
    storage?.setItem(LOCAL_HISTORY_KEY, JSON.stringify(trimmed));
  } catch {
    // Quota exceeded: keep the in-memory result for the current page.
  }
  return trimmed;
}

export function loadLocalHistory(): LocalHistoryEntry[] {
  const storage = getStorage();
  if (!storage) return [];
  try {
    const raw = storage.getItem(LOCAL_HISTORY_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .map(normaliseEntry)
      .filter((entry): entry is LocalHistoryEntry => entry !== null)
      .sort((a, b) => Date.parse(b.saved_at) - Date.parse(a.saved_at));
  } catch {
    return [];
  }
}

export function saveLocalHistory(input: LocalHistoryInput): LocalHistoryEntry[] {
  const entry = normaliseEntry(input);
  if (!entry) return loadLocalHistory();
  const existing = loadLocalHistory().filter((item) => item.id !== entry.id);
  return persist([entry, ...existing]);
}

export function deleteLocalHistory(id: string): LocalHistoryEntry[] {
  const remaining = loadLocalHistory().filter((entry) => entry.id !== id);
  const result = persist(remaining);
  notify();
  return result;
}

export function clearLocalHistory(): LocalHistoryEntry[] {
  const storage = getStorage();
  try {
    storage?.removeItem(LOCAL_HISTORY_KEY);
  } catch {
    // Ignore storage errors; the UI still clears its in-memory list.
  }
  notify();
  return [];
}

export function exportLocalHistory(): string {
  return JSON.stringify(
    {
      format: "sourcewise.browser-local-history",
      version: 1,
      exported_at: new Date().toISOString(),
      storage_scope: "browser-local",
      entries: loadLocalHistory(),
    },
    null,
    2,
  );
}

/**
 * Merge a previously exported file into browser storage.
 *
 * Accepts either the export envelope or a bare array. Invalid JSON or an
 * object with no recognisable entries throws, so the UI can report a real
 * failure instead of silently importing nothing.
 */
export function importLocalHistory(
  raw: string,
): { imported: number; entries: LocalHistoryEntry[] } {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error("The selected file is not valid JSON.");
  }

  const list = Array.isArray(parsed)
    ? parsed
    : parsed &&
        typeof parsed === "object" &&
        Array.isArray((parsed as { entries?: unknown }).entries)
      ? (parsed as { entries: unknown[] }).entries
      : null;

  if (!list) {
    throw new Error(
      "The file does not contain a SourceWise history export (expected an 'entries' array).",
    );
  }

  const incoming = list
    .map(normaliseEntry)
    .filter((entry): entry is LocalHistoryEntry => entry !== null);
  if (incoming.length === 0) {
    throw new Error("The file contained no valid evaluation summaries.");
  }

  const merged = new Map<string, LocalHistoryEntry>();
  for (const entry of [...loadLocalHistory(), ...incoming]) {
    merged.set(entry.id, entry);
  }
  const entries = persist([...merged.values()]);
  notify();
  return { imported: incoming.length, entries };
}
