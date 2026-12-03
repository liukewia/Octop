/* eslint-disable @typescript-eslint/no-explicit-any */
import { useMemo, type CSSProperties, type ReactNode } from "react";

import { cn } from "../lib/utils";
import { ChevronLeftIcon, ChevronRightIcon } from "./icons";
import { Select } from "./select";

export interface PaginationProps {
  current?: number;
  defaultCurrent?: number;
  pageSize?: number;
  defaultPageSize?: number;
  total?: number;
  onChange?: (page: number, pageSize: number) => void;
  onShowSizeChange?: (current: number, size: number) => void;
  showSizeChanger?: boolean;
  pageSizeOptions?: Array<number | string>;
  showQuickJumper?: boolean;
  showTotal?: (total: number, range: [number, number]) => ReactNode;
  hideOnSinglePage?: boolean;
  simple?: boolean;
  size?: "small" | "default";
  align?: "left" | "center" | "right";
  disabled?: boolean;
  className?: string;
  style?: CSSProperties;
  itemRender?: (
    page: number,
    type: "page" | "prev" | "next" | "jump-prev" | "jump-next",
    original: ReactNode,
  ) => ReactNode;
  [key: string]: any;
}

function pageList(
  current: number,
  totalPages: number,
): Array<number | "ellipsis-start" | "ellipsis-end"> {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }
  if (current <= 4) {
    return [1, 2, 3, 4, 5, "ellipsis-end", totalPages];
  }
  if (current >= totalPages - 3) {
    return [
      1,
      "ellipsis-start",
      totalPages - 4,
      totalPages - 3,
      totalPages - 2,
      totalPages - 1,
      totalPages,
    ];
  }
  return [
    1,
    "ellipsis-start",
    current - 1,
    current,
    current + 1,
    "ellipsis-end",
    totalPages,
  ];
}

export function Pagination({
  current = 1,
  pageSize = 10,
  total = 0,
  onChange,
  onShowSizeChange,
  showSizeChanger = false,
  pageSizeOptions = [10, 20, 50, 100],
  showQuickJumper = false,
  showTotal,
  hideOnSinglePage = false,
  simple = false,
  size = "default",
  align = "right",
  disabled = false,
  className,
  style,
}: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(total / Math.max(1, pageSize)));
  const pages = useMemo(
    () => pageList(current, totalPages),
    [current, totalPages],
  );

  if (hideOnSinglePage && totalPages <= 1) return null;

  const goto = (page: number) => {
    if (disabled) return;
    const next = Math.min(Math.max(1, page), totalPages);
    if (next !== current) onChange?.(next, pageSize);
  };

  const buttonClass = cn(
    "inline-flex items-center justify-center rounded-md border border-transparent text-[12px] tabular-nums text-foreground/75 transition-colors",
    "hover:bg-accent hover:text-foreground disabled:pointer-events-none disabled:opacity-40",
    size === "small" ? "size-6" : "size-7",
  );

  if (simple) {
    return (
      <div className={cn("flex items-center gap-1", className)} style={style}>
        <button
          type="button"
          className={buttonClass}
          disabled={current <= 1}
          onClick={() => goto(current - 1)}
        >
          <ChevronLeftIcon className="size-3.5" />
        </button>
        <span className="px-1 text-[12px] tabular-nums text-foreground/80">
          {current} / {totalPages}
        </span>
        <button
          type="button"
          className={buttonClass}
          disabled={current >= totalPages}
          onClick={() => goto(current + 1)}
        >
          <ChevronRightIcon className="size-3.5" />
        </button>
      </div>
    );
  }

  return (
    <div
      data-slot="pagination"
      className={cn(
        "flex flex-wrap items-center gap-2",
        align === "center" && "justify-center",
        align === "right" && "justify-end",
        align === "left" && "justify-start",
        className,
      )}
      style={style}
    >
      {showTotal ? (
        <span className="mr-1 text-[12px] text-muted-foreground">
          {showTotal(total, [
            Math.min((current - 1) * pageSize + 1, total),
            Math.min(current * pageSize, total),
          ])}
        </span>
      ) : null}
      <button
        type="button"
        className={buttonClass}
        disabled={current <= 1}
        onClick={() => goto(current - 1)}
        aria-label="Previous page"
      >
        <ChevronLeftIcon className="size-3.5" />
      </button>
      {pages.map((page, index) =>
        typeof page === "number" ? (
          <button
            key={page}
            type="button"
            onClick={() => goto(page)}
            aria-current={page === current ? "page" : undefined}
            className={cn(
              buttonClass,
              "border",
              page === current
                ? "border-primary bg-primary text-primary-foreground hover:bg-primary/90 hover:text-primary-foreground"
                : "border-transparent",
            )}
          >
            {page}
          </button>
        ) : (
          <span
            key={`${page}-${index}`}
            className="px-1 text-[12px] text-muted-foreground"
          >
            ···
          </span>
        ),
      )}
      <button
        type="button"
        className={buttonClass}
        disabled={current >= totalPages}
        onClick={() => goto(current + 1)}
        aria-label="Next page"
      >
        <ChevronRightIcon className="size-3.5" />
      </button>
      {showSizeChanger ? (
        <div className="w-[92px]">
          <Select
            size="small"
            value={pageSize}
            options={pageSizeOptions.map((option) => ({
              value: Number(option),
              label: `${option} / page`,
            }))}
            onChange={(next: unknown) => {
              onShowSizeChange?.(1, Number(next));
              onChange?.(1, Number(next));
            }}
          />
        </div>
      ) : null}
      {showQuickJumper ? (
        <label className="flex items-center gap-1 text-[12px] text-muted-foreground">
          Go to
          <input
            type="number"
            min={1}
            max={totalPages}
            onKeyDown={(event) => {
              if (event.key !== "Enter") return;
              const value = Number((event.target as HTMLInputElement).value);
              if (!Number.isNaN(value)) goto(value);
            }}
            className="h-7 w-12 rounded-md border border-input bg-background px-1.5 text-center text-[12px] outline-none focus-visible:border-ring"
          />
        </label>
      ) : null}
    </div>
  );
}

export default Pagination;
