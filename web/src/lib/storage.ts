// Per browser conveniences only. Storage can be missing or throw (private
// windows, blocked site data), so every access is guarded and the app works
// without it: the user simply signs in again.
export function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function write(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    /* storage unavailable: keep going in memory */
  }
}
