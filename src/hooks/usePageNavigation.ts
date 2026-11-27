import { useEffect, useMemo, useState } from "react";
import { getAllowedPages, getDefaultPageForRole } from "@/config/roles";
import type { PageId } from "@/types/navigation";
import type { Role } from "@/types/role";

export function usePageNavigation(role: Role) {
  const [page, setPage] = useState<PageId>("dashboard");
  const allowedPages = useMemo(() => getAllowedPages(role), [role]);

  useEffect(() => {
    if (!allowedPages.includes(page)) {
      setPage(getDefaultPageForRole(role));
    }
  }, [role]);

  return { page, allowedPages, setPage };
}
