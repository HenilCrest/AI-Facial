// Dashboard pagination controls (TASK-11.3): reflects and updates the
// `page`/`page_size`/`total` shape `GET /api/v1/reports` returns (§8.11).
import { Button } from "@/components/ui/Button";

export interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (page: number) => void;
}

export function Pagination({ page, pageSize, total, onPageChange }: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  if (totalPages <= 1) return null;

  return (
    <nav
      className="flex items-center justify-center gap-md mt-sm max-sm:flex-wrap max-sm:gap-sm"
      aria-label="Report list pagination"
    >
      <Button
        variant="secondary"
        size="sm"
        className="max-sm:flex-1 max-sm:basis-[120px]"
        onClick={() => onPageChange(page - 1)}
        disabled={page <= 1}
      >
        Previous
      </Button>
      <span className="text-slate text-sm max-sm:flex-1 max-sm:basis-full max-sm:text-center max-sm:order-first">
        Page {page} of {totalPages}
      </span>
      <Button
        variant="secondary"
        size="sm"
        className="max-sm:flex-1 max-sm:basis-[120px]"
        onClick={() => onPageChange(page + 1)}
        disabled={page >= totalPages}
      >
        Next
      </Button>
    </nav>
  );
}
