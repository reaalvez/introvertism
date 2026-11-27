const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ||
  "/api/v1";

export const AUTH_TOKEN_STORAGE_KEY = "schedweave.auth.token";
export const SELECTED_TERM_STORAGE_KEY = "schedweave.selected.termId";

export function getSelectedTermId(): number | null {
  try {
    const raw = window.sessionStorage.getItem(SELECTED_TERM_STORAGE_KEY);
    if (!raw) return null;
    const parsed = Number(raw);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  } catch {
    return null;
  }
}

export function setSelectedTermId(termId: number | null): void {
  try {
    if (termId && termId > 0) {
      window.sessionStorage.setItem(SELECTED_TERM_STORAGE_KEY, String(termId));
    } else {
      window.sessionStorage.removeItem(SELECTED_TERM_STORAGE_KEY);
    }
  } catch {
    // Ignore storage failures in restricted browser contexts.
  }
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "API_ERROR") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export function getStoredToken(): string | null {
  try {
    return window.sessionStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage failures in restricted browser contexts.
  }
}

type RequestOptions = Omit<RequestInit, "body"> & {
  body?: unknown;
  skipAuth?: boolean;
};

async function throwIfError(response: Response, text: string): Promise<void> {
  if (response.ok) return;

  if (response.status === 502 || response.status === 503 || response.status === 504) {
    throw new ApiError(
      "Backend API is unreachable (502 Bad Gateway). Start FastAPI on port 8000 (`npm run dev:backend`).",
      response.status,
      "BAD_GATEWAY",
    );
  }

  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  const errObj =
    parsed && typeof parsed === "object" && "error" in parsed
      ? (parsed as { error?: { code?: string; message?: string } }).error
      : undefined;
  const detail =
    parsed && typeof parsed === "object" && "detail" in parsed
      ? String((parsed as { detail?: unknown }).detail)
      : undefined;

  throw new ApiError(
    errObj?.message || detail || `Request failed (${response.status})`,
    response.status,
    errObj?.code || "HTTP_ERROR",
  );
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { body, skipAuth = false, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);

  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  if (body !== undefined && !isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (!skipAuth) {
    const token = getStoredToken();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const selectedTermId = getSelectedTermId();
  if (selectedTermId !== null && !headers.has("X-Term-Id")) {
    headers.set("X-Term-Id", String(selectedTermId));
  }

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, {
      ...rest,
      headers,
      body:
        body === undefined
          ? undefined
          : isFormData
            ? body
            : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      "Cannot reach the SchedWeave API server. Ensure FastAPI is running on port 8000.",
      0,
      "NETWORK_ERROR",
    );
  }

  const text = await response.text();
  await throwIfError(response, text);

  if (!text) {
    return undefined as T;
  }
  return JSON.parse(text) as T;
}

export async function apiDownloadFile(
  path: string,
  fallbackFilename: string,
): Promise<void> {
  const headers = new Headers();
  const token = getStoredToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const selectedTermId = getSelectedTermId();
  if (selectedTermId !== null) {
    headers.set("X-Term-Id", String(selectedTermId));
  }
  const normalizedPath = path.startsWith("/api/v1")
    ? path
    : `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;

  const response = await fetch(normalizedPath, { headers });
  if (!response.ok) {
    const text = await response.text();
    await throwIfError(response, text);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fallbackFilename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
