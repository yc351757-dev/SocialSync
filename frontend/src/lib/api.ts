const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("socialsync_access_token");
}

export function setStoredToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem("socialsync_access_token", token);
  } else {
    localStorage.removeItem("socialsync_access_token");
  }
}

export function getStoredWorkspaceId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("socialsync_workspace_id");
}

export function setStoredWorkspaceId(id: string | null) {
  if (typeof window === "undefined") return;
  if (id) {
    localStorage.setItem("socialsync_workspace_id", id);
  } else {
    localStorage.removeItem("socialsync_workspace_id");
  }
}

export function resolveMediaUrl(url?: string | null): string {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://")) return url;
  return `${API_BASE}${url.startsWith("/") ? "" : "/"}${url}`;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { workspaceId?: string | null } = {}
): Promise<T> {
  const { workspaceId, headers: customHeaders, body, ...rest } = options;

  const headers = new Headers(customHeaders);
  const token = getStoredToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const wsId = workspaceId ?? getStoredWorkspaceId();
  if (wsId && !headers.has("X-Workspace-Id")) {
    headers.set("X-Workspace-Id", wsId);
  }

  if (body && !(body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers,
    body,
    credentials: "include",
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let detail: unknown = null;
    try {
      const data = await response.json();
      detail = data;
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail)) {
        message = data.detail
          .map((d: { msg?: string }) => d.msg || "Validation error")
          .join(", ");
      } else if (data?.message) {
        message = data.message;
      }
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(message, response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json() as Promise<T>;
}

export { API_BASE };

