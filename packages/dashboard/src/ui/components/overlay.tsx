/* eslint-disable @typescript-eslint/no-explicit-any */
import {
  Children,
  cloneElement,
  isValidElement,
  useCallback,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactElement,
  type ReactNode,
} from "react";

import { cn } from "../lib/utils";
import {
  Portal,
  useDismiss,
  useFloating,
  type Placement,
} from "../lib/floating";
import { Button, type ButtonProps } from "./button";
import { LoadingIcon, TriangleAlertIcon } from "./icons";

type AntPlacement =
  | "top"
  | "topLeft"
  | "topRight"
  | "bottom"
  | "bottomLeft"
  | "bottomRight"
  | "left"
  | "leftTop"
  | "leftBottom"
  | "right"
  | "rightTop"
  | "rightBottom";

function normalize(placement: AntPlacement = "top"): {
  side: Placement;
  alignEnd: boolean;
} {
  switch (placement) {
    case "topLeft":
      return { side: "top", alignEnd: false };
    case "topRight":
      return { side: "top", alignEnd: true };
    case "bottomLeft":
      return { side: "bottom", alignEnd: false };
    case "bottomRight":
      return { side: "bottom", alignEnd: true };
    case "left":
    case "leftTop":
    case "leftBottom":
      return { side: "left", alignEnd: false };
    case "right":
    case "rightTop":
    case "rightBottom":
      return { side: "right", alignEnd: false };
    case "bottom":
      return { side: "bottom", alignEnd: false };
    case "top":
    default:
      return { side: "top", alignEnd: false };
  }
}

function useAnchoredOpen({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  disabled,
  trigger = "hover",
}: {
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  disabled?: boolean;
  trigger?: "hover" | "click" | "focus" | Array<"hover" | "click" | "focus">;
}) {
  const [innerOpen, setInnerOpen] = useState(defaultOpen);
  const open = controlledOpen ?? innerOpen;
  const anchorRef = useRef<HTMLSpanElement>(null);
  const triggers = Array.isArray(trigger) ? trigger : [trigger];
  const [anchorNode, setAnchorNode] = useState<HTMLElement | null>(null);

  const setNode = useCallback((node: HTMLSpanElement | null) => {
    setAnchorNode(node);
    if (node) (anchorRef as { current: HTMLSpanElement | null }).current = node;
  }, []);

  const setOpen = useCallback(
    (next: boolean) => {
      if (disabled) return;
      if (controlledOpen === undefined) setInnerOpen(next);
      onOpenChange?.(next);
    },
    [controlledOpen, onOpenChange, disabled],
  );

  void anchorNode;

  const handlers: Record<string, () => void> = {};
  if (triggers.includes("hover")) {
    handlers.onMouseEnter = () => setOpen(true);
    handlers.onMouseLeave = () => setOpen(false);
  }
  if (triggers.includes("click")) {
    handlers.onClick = () => setOpen(!open);
  }
  if (triggers.includes("focus")) {
    handlers.onFocus = () => setOpen(true);
    handlers.onBlur = () => setOpen(false);
  }

  return {
    open,
    setOpen,
    anchorRef,
    setNode,
    handlers,
    hoverOnly: triggers.includes("hover") && !triggers.includes("click"),
  };
}

/**
 * Turns whatever a `ref` resolved to into the element an overlay anchors on.
 * Controls expose an imperative handle (`{ focus, input }`) rather than the DOM
 * node, so follow the usual `nativeElement` / `input` pointers.
 */
function resolveAnchorElement(value: unknown): HTMLElement | null {
  if (!value) return null;
  if (typeof Element !== "undefined" && value instanceof Element) {
    return value as HTMLElement;
  }
  for (const key of ["nativeElement", "input"] as const) {
    const candidate = (value as Record<string, unknown>)[key];
    if (typeof Element !== "undefined" && candidate instanceof Element) {
      return candidate as HTMLElement;
    }
  }
  return null;
}

/**
 * Trigger element for hover/click overlays.
 *
 * antd clones the child instead of wrapping it, so a Tooltip around a button
 * adds no box of its own — a wrapper span breaks flex/grid layouts and moves
 * the child one level away from where callers (and tests) expect it. Only
 * non-element children (plain text, fragments) fall back to a span.
 */
function TooltipTrigger({
  children,
  handlers,
  setNode,
  className,
}: {
  children?: ReactNode;
  handlers: Record<string, (event?: any) => void>;
  setNode: (node: HTMLElement | null) => void;
  className?: string;
}) {
  const nodes = Children.toArray(children);
  const child = nodes.length === 1 ? nodes[0] : null;
  // A stable identity is essential: React detaches and re-attaches a callback
  // ref whose function identity changed, and re-attaching feeds `setNode`,
  // which re-renders and changes it again — an endless update loop.
  const childRef = useRef<React.Ref<HTMLElement> | undefined>(undefined);
  const mergedRef = useCallback(
    (node: HTMLElement | null) => {
      // A component's imperative handle is not an anchor; resolve the element
      // it points at instead, otherwise `setNode` stores a new object on every
      // attach and re-renders forever.
      const anchor = resolveAnchorElement(node);
      if (anchor) setNode(anchor);
      else if (node === null) setNode(null);
      const target = childRef.current;
      if (typeof target === "function") target(node);
      else if (target && typeof target === "object") {
        (target as { current: HTMLElement | null }).current = node;
      }
    },
    [setNode],
  );
  if (child && isValidElement(child)) {
    const element = child as ReactElement<any>;
    const props = element.props as Record<string, any>;
    const merged: Record<string, unknown> = {};
    for (const [key, handler] of Object.entries(handlers)) {
      const existing = props[key];
      merged[key] = (event: unknown) => {
        handler(event);
        if (typeof existing === "function") existing(event);
      };
    }
    childRef.current =
      (element as unknown as { ref?: React.Ref<HTMLElement> }).ref ?? props.ref;
    return cloneElement(element, {
      ...merged,
      ref: mergedRef,
      className: cn("max-w-full", props.className, className),
    });
  }
  return (
    <span
      ref={setNode as unknown as (node: HTMLSpanElement | null) => void}
      className={cn("inline-flex max-w-full", className)}
      {...handlers}
    >
      {children}
    </span>
  );
}

/* --------------------------------- Tooltip --------------------------------- */

export interface TooltipProps {
  title?: ReactNode;
  placement?: AntPlacement;
  mouseEnterDelay?: number;
  mouseLeaveDelay?: number;
  overlayClassName?: string;
  overlayStyle?: CSSProperties;
  overlayInnerStyle?: CSSProperties;
  color?: string;
  arrow?: boolean;
  destroyOnHidden?: boolean;
  children?: ReactNode;
  trigger?: "hover" | "click" | "focus" | Array<"hover" | "click" | "focus">;
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  disabled?: boolean;
  className?: string;
  [key: string]: any;
}

export function Tooltip({
  title,
  placement = "top",
  mouseEnterDelay = 0.1,
  children,
  overlayClassName,
  overlayStyle,
  overlayInnerStyle,
  color,
  arrow = false,
  trigger = "hover",
  open: controlledOpen,
  defaultOpen,
  onOpenChange,
  disabled,
  className,
}: TooltipProps) {
  const state = useAnchoredOpen({
    open: controlledOpen,
    defaultOpen,
    onOpenChange,
    disabled,
    trigger,
  });
  const [visible, setVisible] = useState(false);
  const timer = useRef<number | null>(null);

  useEffect(() => {
    if (!state.open) {
      setVisible(false);
      return;
    }
    if (mouseEnterDelay <= 0) {
      setVisible(true);
      return;
    }
    timer.current = window.setTimeout(
      () => setVisible(true),
      mouseEnterDelay * 1000,
    );
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, [state.open, mouseEnterDelay]);

  const { side, alignEnd } = normalize(placement);
  const { surfaceRef, style } = useFloating(state.anchorRef, visible, {
    placement: side,
    offset: 8,
    alignEnd,
  });

  const show = visible && title !== undefined && title !== null && title !== "";

  return (
    <>
      <TooltipTrigger
        handlers={state.handlers}
        setNode={state.setNode as (node: HTMLElement | null) => void}
        className={className}
      >
        {children}
      </TooltipTrigger>
      {show ? (
        <Portal>
          <div
            ref={surfaceRef}
            role="tooltip"
            style={{
              ...style,
              ...(color ? { background: color } : undefined),
              ...overlayStyle,
            }}
            className={cn(
              "pointer-events-none max-w-[320px] rounded-md bg-primary px-3 py-1.5 text-xs text-primary-foreground shadow-xs animate-in",
              overlayClassName,
            )}
          >
            <div style={overlayInnerStyle}>{title}</div>
            {arrow ? (
              <span
                className={cn(
                  "absolute size-2 rotate-45 bg-primary",
                  side === "top" && "-bottom-1 left-1/2 -translate-x-1/2",
                  side === "bottom" && "-top-1 left-1/2 -translate-x-1/2",
                  side === "left" && "-right-1 top-1/2 -translate-y-1/2",
                  side === "right" && "-left-1 top-1/2 -translate-y-1/2",
                )}
              />
            ) : null}
          </div>
        </Portal>
      ) : null}
    </>
  );
}

/* --------------------------------- Popover --------------------------------- */

export interface PopoverProps {
  title?: ReactNode;
  content?: ReactNode;
  placement?: AntPlacement;
  overlayClassName?: string;
  overlayStyle?: CSSProperties;
  overlayInnerStyle?: CSSProperties;
  arrow?: boolean;
  destroyOnHidden?: boolean;
  trigger?: "hover" | "click" | "focus" | Array<"hover" | "click" | "focus">;
  open?: boolean;
  defaultOpen?: boolean;
  onOpenChange?: (open: boolean) => void;
  disabled?: boolean;
  mouseEnterDelay?: number;
  children?: ReactNode;
  className?: string;
  [key: string]: any;
}

export function Popover({
  title,
  content,
  placement = "top",
  overlayClassName,
  overlayStyle,
  overlayInnerStyle,
  trigger = "hover",
  arrow = false,
  open: controlledOpen,
  defaultOpen,
  onOpenChange,
  disabled,
  children,
  className,
}: PopoverProps) {
  const state = useAnchoredOpen({
    open: controlledOpen,
    defaultOpen,
    onOpenChange,
    disabled,
    trigger,
  });
  const { side, alignEnd } = normalize(placement);
  const { surfaceRef, style } = useFloating(state.anchorRef, state.open, {
    placement: side,
    offset: 8,
    alignEnd,
  });

  useDismiss(
    [state.anchorRef, surfaceRef],
    () => state.setOpen(false),
    state.open && !state.hoverOnly,
  );

  return (
    <>
      <span
        ref={state.setNode}
        data-slot="dropdown-trigger"
        className={cn("inline-flex max-w-full", className)}
        {...state.handlers}
      >
        {children}
      </span>
      {state.open ? (
        <Portal>
          <div
            ref={surfaceRef}
            data-slot="popover"
            style={{ ...style, ...overlayStyle }}
            className={cn(
              "rounded-md border border-border bg-popover p-4 text-sm text-popover-foreground shadow-md outline-none animate-in",
              overlayClassName,
            )}
          >
            {title ? (
              <div className="mb-1.5 text-sm font-semibold text-foreground">
                {title}
              </div>
            ) : null}
            <div style={overlayInnerStyle}>{content}</div>
            {arrow ? (
              <span
                className={cn(
                  "absolute size-2 rotate-45 border border-border bg-popover",
                  side === "top" &&
                    "-bottom-1 left-1/2 -translate-x-1/2 border-l-0 border-t-0",
                  side === "bottom" &&
                    "-top-1 left-1/2 -translate-x-1/2 border-b-0 border-r-0",
                  side === "left" &&
                    "-right-1 top-1/2 -translate-y-1/2 border-b-0 border-l-0",
                  side === "right" &&
                    "-left-1 top-1/2 -translate-y-1/2 border-r-0 border-t-0",
                )}
              />
            ) : null}
          </div>
        </Portal>
      ) : null}
    </>
  );
}

/* -------------------------------- Popconfirm -------------------------------- */

export interface PopconfirmProps {
  title?: ReactNode;
  description?: ReactNode;
  children?: ReactNode;
  onConfirm?: (event?: unknown) => void | Promise<unknown>;
  onCancel?: (event?: unknown) => void;
  okText?: ReactNode;
  cancelText?: ReactNode;
  okButtonProps?: ButtonProps;
  cancelButtonProps?: ButtonProps;
  okType?: "primary" | "default" | "dashed" | "link" | "text" | "danger";
  icon?: ReactNode;
  placement?: AntPlacement;
  disabled?: boolean;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  overlayClassName?: string;
  overlayStyle?: CSSProperties;
  showCancel?: boolean;
  className?: string;
  [key: string]: any;
}

export function Popconfirm({
  title,
  description,
  children,
  onConfirm,
  onCancel,
  okText = "OK",
  cancelText = "Cancel",
  okButtonProps,
  cancelButtonProps,
  okType = "primary",
  icon,
  placement = "top",
  disabled,
  open: controlledOpen,
  onOpenChange,
  overlayClassName,
  overlayStyle,
  showCancel = true,
  className,
}: PopconfirmProps) {
  const [innerOpen, setInnerOpen] = useState(false);
  const open = controlledOpen ?? innerOpen;
  const anchorRef = useRef<HTMLSpanElement>(null);
  const [busy, setBusy] = useState(false);
  const setOpen = (next: boolean) => {
    if (controlledOpen === undefined) setInnerOpen(next);
    onOpenChange?.(next);
  };
  const { side, alignEnd } = normalize(placement);
  const { surfaceRef, style } = useFloating(anchorRef, open, {
    placement: side,
    offset: 10,
    alignEnd,
  });
  useDismiss([anchorRef, surfaceRef], () => setOpen(false), open);

  const handleConfirm = async () => {
    const result = onConfirm?.();
    if (result && typeof (result as Promise<unknown>).then === "function") {
      setBusy(true);
      try {
        await result;
        setOpen(false);
      } finally {
        setBusy(false);
      }
    } else {
      setOpen(false);
    }
  };

  return (
    <>
      <span
        ref={anchorRef}
        className={cn("inline-flex max-w-full", className)}
        onClick={() => {
          if (disabled) return;
          setOpen(true);
        }}
      >
        {children}
      </span>
      {open ? (
        <Portal>
          <div
            ref={surfaceRef}
            style={{ ...style, ...overlayStyle }}
            className={cn(
              "w-[min(300px,calc(100vw-24px))] rounded-md border border-border bg-popover p-4 text-popover-foreground shadow-md outline-none animate-in",
              overlayClassName,
            )}
          >
            <div className="flex gap-2">
              {icon ?? (
                <TriangleAlertIcon className="mt-0.5 size-4 shrink-0 text-warning" />
              )}
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium leading-5 text-foreground">
                  {title}
                </div>
                {description ? (
                  <div className="mt-1 text-xs leading-[18px] text-muted-foreground">
                    {description}
                  </div>
                ) : null}
              </div>
            </div>
            <div className="mt-3 flex justify-end gap-2">
              {showCancel ? (
                <Button
                  size="small"
                  onClick={() => {
                    onCancel?.();
                    setOpen(false);
                  }}
                  {...cancelButtonProps}
                >
                  {cancelText}
                </Button>
              ) : null}
              <Button
                size="small"
                type={okType === "danger" ? "primary" : okType}
                danger={okType === "danger"}
                loading={busy}
                onClick={() => void handleConfirm()}
                {...okButtonProps}
              >
                {okText}
              </Button>
            </div>
          </div>
        </Portal>
      ) : null}
    </>
  );
}

/* --------------------------------- Dropdown -------------------------------- */

export interface MenuItemType {
  key?: string | number;
  label?: ReactNode;
  icon?: ReactNode;
  danger?: boolean;
  disabled?: boolean;
  type?: "item" | "divider" | "group";
  children?: MenuItemType[];
  onClick?: (info: {
    key: string | number;
    keyPath?: Array<string | number>;
    domEvent: React.MouseEvent;
    item?: MenuItemType;
  }) => void;
  [key: string]: any;
}

export interface MenuProps {
  items?: MenuItemType[];
  onClick?: (info: {
    key: string;
    keyPath: string[];
    domEvent: React.MouseEvent;
    item: MenuItemType;
  }) => void;
  selectedKeys?: string[];
  className?: string;
  style?: CSSProperties;
  mode?: string;
  selectable?: boolean;
  [key: string]: any;
}

export interface DropdownProps {
  menu?: MenuProps;
  overlay?: ReactNode;
  dropdownRender?: (menu: ReactNode) => ReactNode;
  children?: ReactNode;
  trigger?: Array<"click" | "hover" | "contextMenu"> | "click" | "hover";
  placement?: AntPlacement;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  overlayClassName?: string;
  overlayStyle?: CSSProperties;
  disabled?: boolean;
  arrow?: boolean;
  destroyOnHidden?: boolean;
  className?: string;
  [key: string]: any;
}

export function Dropdown({
  menu,
  overlay,
  dropdownRender,
  children,
  trigger = ["hover"],
  placement = "bottomLeft",
  open: controlledOpen,
  onOpenChange,
  overlayClassName,
  overlayStyle,
  disabled,
  className,
}: DropdownProps) {
  const [innerOpen, setInnerOpen] = useState(false);
  const open = controlledOpen ?? innerOpen;
  const anchorRef = useRef<HTMLSpanElement>(null);
  const setOpen = (next: boolean) => {
    if (disabled) return;
    if (controlledOpen === undefined) setInnerOpen(next);
    onOpenChange?.(next);
  };
  const triggers = Array.isArray(trigger) ? trigger : [trigger];
  const { side, alignEnd } = normalize(placement);
  const { surfaceRef, style } = useFloating(anchorRef, open, {
    placement: side,
    offset: 6,
    alignEnd,
    minWidth: 176,
  });
  useDismiss([anchorRef, surfaceRef], () => setOpen(false), open);

  const handleItem = (
    item: MenuItemType,
    keyPath: string[],
    event: React.MouseEvent,
  ) => {
    if (item.disabled) return;
    menu?.onClick?.({
      key: String(item.key ?? ""),
      keyPath,
      domEvent: event,
      item,
    });
    item.onClick?.({
      key: item.key ?? "",
      keyPath,
      domEvent: event,
      item,
    });
    setOpen(false);
  };

  const renderItems = (
    items: MenuItemType[],
    keyPath: string[] = [],
  ): ReactNode =>
    items.map((item, index) => {
      const key = String(item.key ?? index);
      const nextPath = [...keyPath, key];
      if (item.type === "divider") {
        return <div key={`divider-${key}`} className="my-1 h-px bg-border" />;
      }
      if (item.type === "group") {
        return (
          <div key={`group-${key}`} className="pb-1">
            <div className="px-2 py-1.5 text-xs font-medium text-muted-foreground">
              {item.label}
            </div>
            {renderItems(item.children ?? [], nextPath)}
          </div>
        );
      }
      if (item.children && item.children.length > 0) {
        return (
          <div key={key} className="py-0.5">
            <div className="flex items-center gap-2 px-2 py-1 text-xs text-muted-foreground">
              {item.icon}
              {item.label}
            </div>
            <div className="pl-3">{renderItems(item.children, nextPath)}</div>
          </div>
        );
      }
      const selected = menu?.selectedKeys?.includes(key);
      return (
        <button
          key={key}
          type="button"
          role="menuitem"
          // `role="menuitem"` is not a widget that honours the native
          // `disabled` attribute, so the state has to be mirrored for AT.
          aria-disabled={item.disabled ? true : undefined}
          title={typeof item.title === "string" ? item.title : undefined}
          disabled={item.disabled}
          onClick={(event) => handleItem(item, nextPath, event)}
          className={cn(
            "flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-left text-sm text-foreground transition-colors outline-none hover:bg-accent hover:text-accent-foreground focus-visible:bg-accent focus-visible:text-accent-foreground disabled:pointer-events-none disabled:opacity-50",
            item.danger &&
              "text-destructive hover:bg-destructive/10 hover:text-destructive",
            selected && "bg-accent/60 font-medium text-foreground",
          )}
        >
          {item.icon ? (
            <span className="flex shrink-0 items-center [&_svg]:size-4">
              {item.icon}
            </span>
          ) : null}
          <span className="min-w-0 flex-1 truncate">{item.label}</span>
        </button>
      );
    });

  const menuNode = overlay ?? (
    <div role="menu">
      {menu?.items ? renderItems(menu.items) : null}
    </div>
  );

  return (
    <>
      <span
        ref={anchorRef}
        className={cn("inline-flex max-w-full", className)}
        onMouseEnter={
          triggers.includes("hover") ? () => setOpen(true) : undefined
        }
        onMouseLeave={
          triggers.includes("hover") ? () => setOpen(false) : undefined
        }
        onClick={triggers.includes("click") ? () => setOpen(!open) : undefined}
      >
        {children}
      </span>
      {open ? (
        <Portal>
          <div
            ref={surfaceRef}
            style={{ ...style, ...overlayStyle }}
            className={cn(
              "rounded-md border border-border bg-popover p-1 text-popover-foreground shadow-md outline-none animate-in",
              menu?.className,
              overlayClassName,
            )}
          >
            {dropdownRender ? dropdownRender(menuNode) : menuNode}
          </div>
        </Portal>
      ) : null}
    </>
  );
}

/* ------------------------------- misc helpers ------------------------------ */

export function SpinWrapper({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

export function DropdownLoading() {
  return <LoadingIcon className="size-4 animate-spin" />;
}
