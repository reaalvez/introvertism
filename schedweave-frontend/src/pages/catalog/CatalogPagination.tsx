type CatalogPaginationProps = {
  shownCount: number;
  totalCount: number;
};

export function CatalogPagination({
  shownCount,
  totalCount,
}: CatalogPaginationProps) {
  return (
    <div className="table-footer">
      <span>
        Showing {shownCount} of {totalCount} records
      </span>
    </div>
  );
}
