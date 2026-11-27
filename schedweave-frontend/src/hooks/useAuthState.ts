import { useCallback, useEffect, useState } from "react";
import {
  fetchCurrentUser,
  loginWithPassword,
  logoutSession,
  type ApiAuthUser,
} from "@/api/auth";
import {
  ROLE_AVATARS,
  ROLE_DISPLAY_NAMES,
  isValidRole,
} from "@/config/roles";
import { getStoredToken, setStoredToken } from "@/lib/apiClient";
import type { AuthUser, LoginCredentials } from "@/types/auth";

const AUTH_STORAGE_KEY = "schedweave.auth.session";

function mapApiUser(apiUser: ApiAuthUser): AuthUser {
  const role = isValidRole(apiUser.role) ? apiUser.role : "Faculty";
  return {
    userId: apiUser.user_id,
    email: apiUser.email,
    role,
    displayName: apiUser.display_name || ROLE_DISPLAY_NAMES[role],
    avatar: apiUser.avatar || ROLE_AVATARS[role],
  };
}

function readStoredSession(): AuthUser | null {
  try {
    const raw = window.sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw || !getStoredToken()) {
      return null;
    }

    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null) {
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
      return null;
    }

    const candidate = parsed as Record<string, unknown>;
    if (
      typeof candidate.email !== "string" ||
      candidate.email.trim().length === 0 ||
      !isValidRole(candidate.role)
    ) {
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
      return null;
    }

    return {
      userId:
        typeof candidate.userId === "number" ? candidate.userId : undefined,
      email: candidate.email.trim(),
      role: candidate.role,
      displayName:
        typeof candidate.displayName === "string" && candidate.displayName
          ? candidate.displayName
          : ROLE_DISPLAY_NAMES[candidate.role],
      avatar:
        typeof candidate.avatar === "string" && candidate.avatar
          ? candidate.avatar
          : ROLE_AVATARS[candidate.role],
    };
  } catch {
    return null;
  }
}

function writeStoredSession(session: AuthUser | null): void {
  try {
    if (session) {
      window.sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    } else {
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
    }
  } catch {
    // Fall back to in-memory session when storage is unavailable.
  }
}

export function useAuthState() {
  const [user, setUser] = useState<AuthUser | null>(() => readStoredSession());

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      return;
    }

    let cancelled = false;
    fetchCurrentUser()
      .then((apiUser) => {
        if (cancelled) return;
        const hydrated = mapApiUser(apiUser);
        writeStoredSession(hydrated);
        setUser(hydrated);
      })
      .catch(() => {
        if (cancelled) return;
        setStoredToken(null);
        writeStoredSession(null);
        setUser(null);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async ({ email, password }: LoginCredentials) => {
    const trimmedEmail = email.trim();
    const result = await loginWithPassword(trimmedEmail, password);
    setStoredToken(result.access_token);
    const session = mapApiUser(result.user);
    writeStoredSession(session);
    setUser(session);
  }, []);

  const logout = useCallback(() => {
    if (getStoredToken()) {
      void logoutSession().catch(() => {
        // Ignore network errors while clearing local session.
      });
    }
    setStoredToken(null);
    writeStoredSession(null);
    setUser(null);
  }, []);

  return {
    user,
    loggedIn: user !== null,
    login,
    logout,
  };
}
