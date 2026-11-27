import type { ReactNode } from "react";
import { PAGE_META } from "@/config/pageMeta";
import type { PageId } from "@/types/navigation";

type PageHeaderProps = {
  page: PageId;
  action?: ReactNode;
};

export function PageHeader({ page, action }: PageHeaderProps) {
  const [title, description] = PAGE_META[page];

  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}
