/* eslint-disable @typescript-eslint/no-explicit-any */
import { useId, useState, type CSSProperties, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";

import { cn } from "../lib/utils";

/* ---------------------------------- Tabs ----------------------------------- */

export interface TabItem {
  key: string;
  label?: ReactNode;
  children?: ReactNode;
  icon?: ReactNode;
  disabled?: boolean;
  closable?: boolean;
  forceRender?: boolean;
  [key: string]: any;
}

export function Tabs({
  items = [],
  activeKey,
  defaultActiveKey,
  onChange,
  onTabClick,
  // Kept in the signature so existing call sites keep type-checking, but the
  // default presentation is shadcn's pill track; callers may opt into "line".
  type: _type = "line",
  variant = "pill",
  size = "middle",
  tabBarExtraContent,
  tabBarStyle,
  destroyInactiveTabPane,
  destroyOnHidden,
  centered,
  tabPosition = "top",
  className,
  style,
  hideAdd,
  onEdit,
  ...rest
}: {
  items?: TabItem[];
  activeKey?: string;
  defaultActiveKey?: string;
  onChange?: (activeKey: string) => void;
  onTabClick?: (key: string, event: React.MouseEvent) => void;
  type?: "line" | "card" | "editable-card";
  variant?: "pill" | "line";
  size?: "small" | "middle" | "large";
  tabBarExtraContent?: ReactNode;
  tabBarStyle?: CSSProperties;
  destroyInactiveTabPane?: boolean;
  destroyOnHidden?: boolean;
  centered?: boolean;
  tabPosition?: "top" | "bottom" | "left" | "right";
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  const isLine = variant === "line";
  const [innerKey, setInnerKey] = useState(defaultActiveKey ?? items[0]?.key);
  const current = activeKey ?? innerKey;
  const destroy = destroyInactiveTabPane ?? destroyOnHidden ?? false;
  const hasPanels = items.some((item) => item.children !== undefined);
  // Tabs and their panels must reference each other: a panel with no
  // accessible name is invisible to `getByRole("tabpanel", { name })`.
  const baseId = `octop-tabs-${useId()}`;
  const tabId = (key: string) => `${baseId}-tab-${key.replace(/[^\w-]/g, "_")}`;
  const panelId = (key: string) =>
    `${baseId}-panel-${key.replace(/[^\w-]/g, "_")}`;

  const activate = (key: string, event?: React.MouseEvent) => {
    if (activeKey === undefined) setInnerKey(key);
    onChange?.(key);
    if (event) onTabClick?.(key, event);
  };

  return (
    <div
      data-slot="tabs"
      className={cn("w-full", className)}
      style={style}
      {...rest}
    >
      <div
        data-slot="tabs-header"
        className={cn(
          "flex items-center gap-2",
          tabPosition === "bottom" && "order-2",
          centered && "justify-center",
        )}
      >
        <div
          role="tablist"
          data-slot="tabs-list"
          className={cn(
            isLine
              ? "inline-flex w-full max-w-full min-w-0 items-center justify-start gap-5 border-b border-border text-muted-foreground overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
              : "inline-flex h-9 max-w-full min-w-0 items-center justify-start gap-0.5 rounded-lg bg-muted p-[3px] text-muted-foreground overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden",
            centered && "mx-auto",
          )}
          style={tabBarStyle}
        >
          {items.map((item) => {
            const active = item.key === current;
            return (
              <button
                key={item.key}
                type="button"
                role="tab"
                id={tabId(item.key)}
                aria-selected={active}
                aria-controls={panelId(item.key)}
                disabled={item.disabled}
                onClick={(event) => activate(item.key, event)}
                className={cn(
                  isLine
                    ? cn(
                        "relative inline-flex h-9 shrink-0 cursor-pointer items-center justify-center gap-1.5 whitespace-nowrap px-0.5 pb-2.5 pt-1.5 text-sm font-medium outline-none transition-colors focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
                        size === "small" && "h-8 text-xs",
                        active
                          ? "text-foreground after:absolute after:inset-x-0 after:-bottom-px after:h-0.5 after:bg-foreground"
                          : "text-muted-foreground hover:text-foreground",
                      )
                    : cn(
                        "inline-flex h-[calc(100%-1px)] shrink-0 cursor-pointer items-center justify-center gap-1.5 whitespace-nowrap rounded-md border border-transparent px-2.5 py-1 text-sm font-medium outline-none transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
                        size === "small" && "px-2 text-xs",
                        size === "large" && "px-4",
                        active
                          ? "border-border/50 bg-background text-foreground shadow-xs dark:border-border dark:bg-card dark:text-foreground"
                          : "hover:text-foreground",
                      ),
                  item.disabled && "pointer-events-none opacity-50",
                )}
              >
                {item.icon ? (
                  <span className="flex items-center [&_svg]:size-3.5">
                    {item.icon}
                  </span>
                ) : null}
                {item.label}
              </button>
            );
          })}
        </div>
        {tabBarExtraContent ? (
          <div className="ml-auto flex shrink-0 items-center gap-2">
            {tabBarExtraContent}
          </div>
        ) : null}
      </div>
      {hasPanels ? (
        <div data-slot="tabs-content" className="pt-3">
          {items.map((item) =>
            item.key === current ? (
              <div
                key={item.key}
                role="tabpanel"
                data-slot="tabs-panel"
                data-state="active"
                id={panelId(item.key)}
                aria-labelledby={tabId(item.key)}
                tabIndex={0}
              >
                {item.children}
              </div>
            ) : destroy ? null : item.forceRender ? (
              <div
                key={item.key}
                data-slot="tabs-panel"
                data-state="inactive"
                className="hidden"
                aria-hidden
              >
                {item.children}
              </div>
            ) : null,
          )}
        </div>
      ) : null}
      {hideAdd || onEdit ? null : null}
    </div>
  );
}

/* -------------------------------- Segmented -------------------------------- */

export interface SegmentedOption {
  label?: ReactNode;
  value?: string | number;
  icon?: ReactNode;
  disabled?: boolean;
  title?: string;
  className?: string;
  [key: string]: any;
}

export function Segmented<T extends string | number = string | number>({
  options = [],
  value,
  defaultValue,
  onChange,
  block,
  size = "middle",
  disabled,
  className,
  style,
  ...rest
}: {
  options?: Array<SegmentedOption | string | number>;
  value?: T;
  defaultValue?: T;
  onChange?: (value: any) => void;
  block?: boolean;
  size?: "small" | "middle" | "large";
  disabled?: boolean;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  const normalized: SegmentedOption[] = options.map((option) =>
    typeof option === "object" && option !== null
      ? option
      : { label: String(option), value: option as string | number },
  );
  const [inner, setInner] = useState<T>(
    (defaultValue ?? normalized[0]?.value) as T,
  );
  const current = value ?? inner;

  return (
    <div
      // antd's Segmented is a radio group, not a tab list: the options pick a
      // value rather than swap panels, and assistive tech announces "x of y".
      role="radiogroup"
      data-slot="segmented"
      className={cn(
        "inline-flex h-9 items-center gap-0.5 rounded-lg bg-muted p-[3px] text-muted-foreground",
        block && "flex w-full",
        disabled && "pointer-events-none opacity-50",
        className,
      )}
      style={style}
      {...rest}
    >
      {normalized.map((option) => {
        const active = option.value === current;
        return (
          <button
            key={String(option.value)}
            type="button"
            role="radio"
            aria-checked={active}
            aria-disabled={option.disabled || undefined}
            disabled={option.disabled}
            title={option.title}
            onClick={() => {
              if (value === undefined) setInner(option.value as T);
              onChange?.(option.value as T);
            }}
            className={cn(
              "inline-flex h-[calc(100%-1px)] flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-md border border-transparent text-sm font-medium transition-[color,box-shadow] outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
              size === "small" && "px-2 py-1 text-xs",
              size === "large" && "px-4 py-1",
              size !== "small" && size !== "large" && "px-3 py-1",
              active
                ? "border-border/50 bg-background text-foreground shadow-xs dark:border-border dark:bg-card dark:text-foreground"
                : "text-muted-foreground hover:text-foreground",
              option.disabled && "pointer-events-none opacity-50",
              option.className,
            )}
          >
            {option.icon ? (
              <span className="flex items-center [&_svg]:size-3.5">
                {option.icon}
              </span>
            ) : null}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

/* -------------------------------- Collapse --------------------------------- */

export interface CollapseItem {
  key: string;
  label?: ReactNode;
  children?: ReactNode;
  extra?: ReactNode;
  showArrow?: boolean;
  forceRender?: boolean;
  disabled?: boolean;
  [key: string]: any;
}

export function Collapse({
  items = [],
  activeKey,
  defaultActiveKey,
  onChange,
  accordion,
  bordered = true,
  ghost,
  size = "middle",
  expandIconPosition = "start",
  expandIcon,
  className,
  style,
  ...rest
}: {
  items?: CollapseItem[];
  activeKey?: string | string[];
  defaultActiveKey?: string | string[];
  onChange?: (key: string | string[]) => void;
  accordion?: boolean;
  bordered?: boolean;
  ghost?: boolean;
  size?: "small" | "middle" | "large";
  expandIconPosition?: "start" | "end";
  expandIcon?: (panelProps: { isActive: boolean }) => ReactNode;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  const normalize = (key?: string | string[]) =>
    key === undefined ? [] : Array.isArray(key) ? key : [key];
  const [inner, setInner] = useState<string[]>(normalize(defaultActiveKey));
  const openKeys = activeKey !== undefined ? normalize(activeKey) : inner;

  const toggle = (key: string) => {
    let next: string[];
    if (accordion) {
      next = openKeys.includes(key) ? [] : [key];
    } else {
      next = openKeys.includes(key)
        ? openKeys.filter((item) => item !== key)
        : [...openKeys, key];
    }
    if (activeKey === undefined) setInner(next);
    onChange?.(accordion ? next[0] ?? "" : next);
  };

  return (
    <div
      className={cn(
        "w-full",
        !ghost && bordered && "overflow-hidden rounded-lg border border-border",
        ghost && "flex flex-col gap-1",
        className,
      )}
      style={style}
      {...rest}
    >
      {items.map((item, index) => {
        const active = openKeys.includes(item.key);
        return (
          <div
            key={item.key}
            className={cn(
              !ghost && bordered && index > 0 && "border-t border-border",
              ghost && "rounded-lg border border-border",
            )}
          >
            <button
              type="button"
              data-slot="collapse-header"
              aria-expanded={active}
              disabled={item.disabled}
              onClick={() => toggle(item.key)}
              className={cn(
                "flex w-full items-center gap-2 bg-transparent text-left outline-none transition-all hover:underline focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
                size === "small" ? "px-3 py-2 text-xs" : "px-4 py-3 text-sm",
                item.disabled && "pointer-events-none opacity-50",
              )}
            >
              {item.showArrow !== false && expandIconPosition === "start" ? (
                <span className="flex shrink-0 items-center text-muted-foreground">
                  {expandIcon ? (
                    expandIcon({ isActive: active })
                  ) : (
                    <ChevronDown
                      className={cn(
                        "size-4 transition-transform duration-200",
                        active && "rotate-180",
                      )}
                    />
                  )}
                </span>
              ) : null}
              <span className="min-w-0 flex-1 font-medium text-foreground">
                {item.label}
              </span>
              {item.extra ? (
                <span className="shrink-0">{item.extra}</span>
              ) : null}
              {item.showArrow !== false && expandIconPosition === "end" ? (
                <span className="flex shrink-0 items-center text-muted-foreground">
                  {expandIcon ? (
                    expandIcon({ isActive: active })
                  ) : (
                    <ChevronDown
                      className={cn(
                        "size-4 transition-transform duration-200",
                        active && "rotate-180",
                      )}
                    />
                  )}
                </span>
              ) : null}
            </button>
            {active ? (
              <div className="px-4 pb-4 pt-0 text-sm text-muted-foreground">
                {item.children}
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
