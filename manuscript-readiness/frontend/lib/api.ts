/** Small fetch wrapper for the FastAPI backend (same origin; Next.js forwards /api/*). */

export class ApiError extends Error {
  constructor(
    public status: number,
    public key: string,
    public messages: Record<string, string>,
  ) {
    super(messages.en ?? key);
  }
  text(locale: string): string {
    return this.messages[locale] ?? this.messages.en ?? this.key;
  }
}

async function handle<T>(res: Response): Promise<T> {
  if (res.ok) return (await res.json()) as T;
  let key = `http_${res.status}`;
  let messages: Record<string, string> = { en: `${res.status} ${res.statusText}` };
  try {
    const body = await res.json();
    const d = body?.detail;
    if (d && typeof d === "object" && d.message_key) {
      key = d.message_key;
      messages = d.message ?? messages;
    } else if (Array.isArray(d)) {
      messages = { en: d.map((x: { msg?: string }) => x.msg).join("; ") };
    }
  } catch {
    /* not JSON */
  }
  throw new ApiError(res.status, key, messages);
}

export const api = {
  get: <T>(path: string) => fetch(path, { cache: "no-store" }).then((r) => handle<T>(r)),
  post: <T>(path: string, body: unknown) =>
    fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => handle<T>(r)),
  put: <T>(path: string, body: unknown) =>
    fetch(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => handle<T>(r)),
  patch: <T>(path: string, body: unknown) =>
    fetch(path, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => handle<T>(r)),
  del: <T>(path: string) => fetch(path, { method: "DELETE" }).then((r) => handle<T>(r)),
  upload: <T>(path: string, form: FormData) => fetch(path, { method: "POST", body: form }).then((r) => handle<T>(r)),
};

export function errorText(e: unknown, locale: string): string {
  if (e instanceof ApiError) return e.text(locale);
  return e instanceof Error ? e.message : String(e);
}

/** The browser locale for dates in an interface language. Arabic keeps the Latin digits used everywhere else. */
const DATE_LOCALES: Record<string, string> = { en: "en-GB", ms: "ms-MY", zh: "zh-CN", ta: "ta-MY", ar: "ar-u-nu-latn" };

export function dateLocale(locale: string): string {
  return DATE_LOCALES[locale] ?? locale;
}

export function formatDate(iso: string | null | undefined, locale: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleDateString(dateLocale(locale), { day: "numeric", month: "short", year: "numeric" });
}
