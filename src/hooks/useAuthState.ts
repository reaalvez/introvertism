import { useCallback, useState } from "react";
import {
  ROLE_AVATARS,
  ROLE_DISPLAY_NAMES,
  isValidRole,
} from "@/config/roles";
import type { AuthUser, LoginCredentials } from "@/types/auth";

const AUTH_STORAGE_KEY = "schedweave.auth.session";

function readStoredSession(): AuthUser | null {
  try {
    const raw = window.sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) {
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
      email: candidate.email.trim(),
      role: candidate.role,
      displayName: ROLE_DISPLAY_NAMES[candidate.role],
      avatar: ROLE_AVATARS[candidate.role],
    };
  } catch {
    return null;
  }
}

export function useAuthState() {
  const [user, setUser] = useState<AuthUser | null>(() => readStoredSession());

  const login = useCallback(({ email, role }: LoginCredentials) => {
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !isValidRole(role)) {
      return;
    }

    const session: AuthUser = {
      email: trimmedEmail,
      role,
      displayName: ROLE_DISPLAY_NAMES[role],
      avatar: ROLE_AVATARS[role],
    };

    try {
      window.sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    } catch {
      // Fall back to in-memory session when storage is unavailable.
    }

    setUser(session);
  }, []);

  const logout = useCallback(() => {
    try {
      window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
    } catch {
      // Ignore storage cleanup errors.
    }

    setUser(null);
  }, []);

  return {
    user,
    loggedIn: user !== null,
    login,
    logout,
  };
}
