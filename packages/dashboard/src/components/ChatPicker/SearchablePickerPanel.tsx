import type { ReactNode } from "react";
import { cn } from "@octop/ui";
import { Search } from "lucide-react";
import { useFilteredList } from "../../hooks/useFilteredList";

export const pickerStyles = {
  itemText: "flex min-w-0 flex-1 flex-col gap-0.5",
  itemName: "truncate text-[13px] leading-[1.25] font-medium text-foreground",
  itemDesc: "truncate text-[11px] leading-[1.3] text-muted-foreground",
} as const;

export type PickerPanelWidth = "wide" | "narrow" | "compact";

interface SearchablePickerPanelProps<T> {
  items: T[];
  filterFn: (item: T, query: string) => boolean;
  searchPlaceholder: string;
  emptyMessage: string;
  width?: PickerPanelWidth;
  renderItem: (item: T) => ReactNode;
  /** Optional grouping: consecutive items with the same key get a header. */
  getGroupKey?: (item: T) => string;
  renderGroupHeader?: (key: string, firstItem: T) => ReactNode;
  footerIcon: ReactNode;
  footerLabel: string;
  onFooterClick: () => void;
  /** Soften the footer (e.g. remote-bridge “edit on peer” hint). */
  footerMuted?: boolean;
  /** Optional row(s) rendered between the list and the primary footer. */
  beforeFooter?: ReactNode;
}

export default function SearchablePickerPanel<T>({
  items,
  filterFn,
  searchPlaceholder,
  emptyMessage,
  width = "wide",
  renderItem,
  getGroupKey,
  renderGroupHeader,
  footerIcon,
  footerLabel,
  onFooterClick,
  footerMuted = false,
  beforeFooter,
}: SearchablePickerPanelProps<T>) {
  const { query, setQuery, filtered } = useFilteredList(items, filterFn);
  const panelClass = cn(
    "flex flex-col bg-popover",
    width === "compact"
      ? "w-[240px] max-w-[min(240px,calc(100vw-32px))]"
      : width === "narrow"
      ? "w-[280px] max-w-[min(280px,calc(100vw-32px))]"
      : "w-[360px] max-w-[min(360px,calc(100vw-32px))]",
  );

  return (
    <div className={panelClass} data-picker-panel="">
      <div
        className="relative border-b border-border/60 px-3 py-2.5"
        data-picker-search=""
      >
        <input
          type="search"
          className="w-full border-0 bg-transparent pr-[26px] text-[13px] text-foreground outline-none placeholder:text-muted-foreground/70"
          placeholder={searchPlaceholder}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <Search
          size={15}
          className="pointer-events-none absolute top-1/2 right-3.5 -translate-y-1/2 text-muted-foreground/70"
          aria-hidden
        />
      </div>

      <div className="max-h-[320px] overflow-y-auto py-1" data-picker-list="">
        {filtered.length === 0 ? (
          <div className="px-4 py-6 text-center text-[13px] text-muted-foreground">
            {emptyMessage}
          </div>
        ) : (
          filtered.map((item, index) => {
            const groupKey = getGroupKey?.(item) ?? "";
            const prevKey =
              index > 0 ? getGroupKey?.(filtered[index - 1]) ?? "" : null;
            const showHeader =
              Boolean(getGroupKey && renderGroupHeader) && groupKey !== prevKey;
            return (
              <div key={index}>
                {showHeader ? renderGroupHeader?.(groupKey, item) : null}
                {renderItem(item)}
              </div>
            );
          })
        )}
      </div>

      {beforeFooter}

      <button
        type="button"
        className={cn(
          "flex w-full items-center justify-center gap-1.5 border-0 border-t border-border/60 bg-transparent px-3 py-2.5 text-[13px] transition-colors duration-150",
          footerMuted
            ? "cursor-default text-muted-foreground"
            : "cursor-pointer text-foreground/80 hover:bg-accent hover:text-foreground",
        )}
        data-picker-footer=""
        onClick={onFooterClick}
      >
        {footerIcon}
        <span>{footerLabel}</span>
      </button>
    </div>
  );
}
