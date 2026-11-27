import { ChevronLeft, ChevronRight } from "lucide-react";

type CatalogPaginationProps = {
  totalCount: number;
};

export function CatalogPagination({ totalCount }: CatalogPaginationProps) {
  return (
    <div className="table-footer">
      <span>Showing 1–5 of {totalCount}</span>
      <div>
        <button>
          <ChevronLeft size={15} />
        </button>
        <button className="active">1</button>
        <button>2</button>
        <button>
          <ChevronRight size={15} />
        </button>
      </div>
    </div>
  );
}
