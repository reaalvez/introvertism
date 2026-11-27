import { useCallback, useEffect, useMemo, useState } from "react";
import {
  canAccessPage,
  getAllowedPages,
  getDefaultPageForRole,
  isPageId,
} from "@/config/roles";
import type { AuthUser } from "@/types/auth";
import type { PageId } from "@/types/navigation";

export const LOGIN_PATH = "/login";

type LocationSnapshot = {
  pathname: string;
  search: string;
};

function readLocation(): LocationSnapshot {
  return {
    pathname: window.location.pathname || "/",
    search: window.location.search || "",
  };
}

function pageToPath(page: PageId): string {
  return `/${page}`;
}

function pathToPage(pathname: string): PageId | null {
  const normalized = pathname.replace(/^\/+|\/+$/g, "");
  return isPageId(normalized) ? normalized : null;
}

function readNextPageFromSearch(search: string): PageId | null {
  const params = new URLSearchParams(search);
  const next = params.get("next");
  if (!next) {
    return null;
  }
  return pathToPage(next);
}

function buildLoginUrl(nextPage: PageId | null): string {
  if (!nextPage) {
    return LOGIN_PATH;
  }
  const params = new URLSearchParams({ next: pageToPath(nextPage) });
  return `${LOGIN_PATH}?${params.toString()}`;
}

export function usePageNavigation(user: AuthUser | null) {
  const [location, setLocation] = useState<LocationSnapshot>(() =>
    readLocation(),
  );

  useEffect(() => {
    const handlePopState = () => {
      setLocation(readLocation());
    };

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const allowedPages = useMemo(
    () => (user ? getAllowedPages(user.role) : ([] as readonly PageId[])),
    [user],
  );

  const requestedPage = pathToPage(location.pathname);
  const nextPageFromQuery = readNextPageFromSearch(location.search);

  const resolvedPage: PageId | null = useMemo(() => {
    if (!user) {
      return null;
    }

    if (location.pathname === LOGIN_PATH || location.pathname === "/") {
      if (nextPageFromQuery && canAccessPage(user.role, nextPageFromQuery)) {
        return nextPageFromQuery;
      }
      return getDefaultPageForRole(user.role);
    }

    if (requestedPage && canAccessPage(user.role, requestedPage)) {
      return requestedPage;
    }

    return getDefaultPageForRole(user.role);
  }, [user, location.pathname, requestedPage, nextPageFromQuery]);

  const redirectedFrom: PageId | null = useMemo(() => {
    if (user) {
      return null;
    }
    return requestedPage ?? nextPageFromQuery;
  }, [user, requestedPage, nextPageFromQuery]);

  useEffect(() => {
    const currentUrl = `${window.location.pathname}${window.location.search}`;

    if (!user) {
      const targetUrl = buildLoginUrl(redirectedFrom);
      if (currentUrl !== targetUrl) {
        window.history.replaceState(null, "", targetUrl);
        setLocation(readLocation());
      }
      return;
    }

    if (resolvedPage) {
      const targetUrl = pageToPath(resolvedPage);
      if (currentUrl !== targetUrl) {
        window.history.replaceState(null, "", targetUrl);
        setLocation(readLocation());
      }
    }
  }, [user, redirectedFrom, resolvedPage]);

  const navigate = useCallback(
    (targetPage: PageId) => {
      if (!user) {
        const targetUrl = buildLoginUrl(targetPage);
        window.history.replaceState(null, "", targetUrl);
        setLocation(readLocation());
        return;
      }

      if (!canAccessPage(user.role, targetPage)) {
        const fallbackUrl = pageToPath(getDefaultPageForRole(user.role));
        window.history.replaceState(null, "", fallbackUrl);
        setLocation(readLocation());
        return;
      }

      const targetUrl = pageToPath(targetPage);
      if (`${window.location.pathname}${window.location.search}` !== targetUrl) {
        window.history.pushState(null, "", targetUrl);
        setLocation(readLocation());
      }
    },
    [user],
  );

  const resetToLogin = useCallback(() => {
    window.history.replaceState(null, "", LOGIN_PATH);
    setLocation(readLocation());
  }, []);

  return {
    page: resolvedPage,
    allowedPages,
    redirectedFrom,
    setPage: navigate,
    resetToLogin,
  };
}
