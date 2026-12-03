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
  type = "line",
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
  const [innerKey, setInnerKey] = useState(defaultActiveKey ?? items[0]?.key);
  const current = activeKey ?? innerKey;
  const destroy = destroyInactiveTabPane ?? destroyOnHidden ?? false;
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
    <div className={cn("w-full", className)} style={style} {...rest}>
      <div
        className={cn(
          "flex items-center gap-2",
          tabPosition === "bottom" && "order-2",
          centered && "justify-center",
        )}
      >
        <div
          role="tablist"
          className={cn(
            "flex min-w-0 flex-1 items-center gap-0 overflow-x-auto",
            type === "line" && "border-b border-border",
            type === "card" && "gap-1",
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
                  "relative -mb-px inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap border-b-2 border-transparent font-medium transition-colors",
                  size === "small"
                    ? "px-2.5 py-1.5 text-[12px]"
                    : "px-3 py-2 text-[13px]",
                  active
                    ? "text-foreground"
                    : "text-muted-foreground hover:text-foreground",
                  active && type === "line" && "border-primary",
                  type === "card" && "mb-0 rounded-t-md border border-b-0",
                  type === "card" && active && "border-border bg-card",
                  type === "card" &&
                    !active &&
                    "border-transparent hover:bg-accent/60",
                  item.disabled && "pointer-events-none opacity-45",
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
          <div className="flex shrink-0 items-center gap-2 pb-1">
            {tabBarExtraContent}
          </div>
        ) : null}
      </div>
      <div className={cn(tabPosition === "bottom" ? "pt-3" : "pt-3")}>
        {items.map((item) =>
          item.key === current ? (
            <div
              key={item.key}
              role="tabpanel"
              id={panelId(item.key)}
              aria-labelledby={tabId(item.key)}
              tabIndex={0}
            >
              {item.children}
            </div>
          ) : destroy ? null : item.forceRender ? (
            <div key={item.key} className="hidden" aria-hidden>
              {item.children}
            </div>
          ) : null,
        )}
      </div>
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
        "inline-flex items-center gap-0.5 rounded-lg bg-muted p-0.5",
        block && "flex w-full",
        disabled && "pointer-events-none opacity-55",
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
              "inline-flex flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-md font-medium transition-colors",
              size === "small"
                ? "px-2 py-1 text-[11px]"
                : size === "large"
                ? "px-3.5 py-1.5 text-[13px]"
                : "px-2.5 py-1 text-[12px]",
              active
                ? "bg-background text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground",
              option.disabled && "pointer-events-none opacity-45",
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
                "flex w-full items-center gap-2 bg-transparent text-left transition-colors hover:bg-accent/40",
                size === "small"
                  ? "px-2.5 py-1.5 text-[12px]"
                  : "px-3 py-2 text-[13px]",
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
                        "size-3.5 transition-transform",
                        active && "rotate-180",
                      )}
                    />
                  )}
                </span>
              ) : null}
              <span className="min-w-0 flex-1 font-medium text-foreground/85">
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
                        "size-3.5 transition-transform",
                        active && "rotate-180",
                      )}
                    />
                  )}
                </span>
              ) : null}
            </button>
            {active ? (
              <div className="px-3 pb-3 text-[13px] text-foreground/80">
                {item.children}
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
