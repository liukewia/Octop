import type { TFunction } from "i18next";
import { Tooltip } from "@/ui";
import { cn } from "@octop/ui";
import { prefetchRoute } from "../routes/prefetch";
import type { NavItem } from "./sidebarNav";

export default function SidebarCollapsedIconNav({
  items,
  selectedKey,
  onNavigate,
  role,
  hasUpdate,
  t,
}: {
  items: NavItem[];
  selectedKey: string;
  onNavigate: (path: string) => void;
  role: string | null;
  hasUpdate: boolean;
  t: TFunction<"translation", undefined>;
}) {
  return (
    <div
      data-slot="sidebar-collapsed-nav"
      className="flex flex-col items-center gap-1 pt-1 pb-2"
    >
      {items.map((item) => {
        const active = selectedKey === item.key;
        const showUpdateBadge =
          item.key === "admin-advanced" && role === "admin" && hasUpdate;
        return (
          <Tooltip
            key={item.key}
            title={`${t(item.labelKey)}${
              showUpdateBadge
                ? ` (${t("nav.newVersionBadge", "有新版本")})`
                : item.badge
                ? ` (${item.badge})`
                : ""
            }`}
            placement="right"
            mouseEnterDelay={0.2}
          >
            <button
              type="button"
              data-slot="sidebar-collapsed-nav-btn"
              data-nav-key={item.key}
              data-active={active ? "true" : undefined}
              className={cn(
                "relative flex size-[34px] shrink-0 cursor-pointer items-center justify-center rounded-md border-0 p-0 transition-colors duration-150",
                active
                  ? "bg-sidebar-accent text-sidebar-accent-foreground"
                  : "bg-transparent text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
              )}
              onClick={() => onNavigate(item.path)}
              onMouseEnter={() => prefetchRoute(item.path)}
              aria-label={t(item.labelKey)}
              aria-current={active ? "page" : undefined}
            >
              {item.icon}
              {showUpdateBadge ? (
                <span className="pointer-events-none absolute top-1 right-1 z-[2] flex h-[14px] w-auto min-w-[14px] items-center justify-center rounded-[7px] bg-destructive px-[3px] text-[8px] leading-[1.2] font-semibold tracking-normal whitespace-nowrap text-white max-md:text-[9px]">
                  {t("nav.newVersionBadgeShort", "新")}
                </span>
              ) : null}
              {item.badge && (
                <span className="nav-badge-new nav-badge-new--collapsed pointer-events-none absolute top-px right-px z-[2] flex size-[14px] items-center justify-center rounded-full text-[7px] leading-none font-bold">
                  {item.badge.charAt(0).toUpperCase()}
                </span>
              )}
            </button>
          </Tooltip>
        );
      })}
    </div>
  );
}
