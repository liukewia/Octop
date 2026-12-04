/* eslint-disable @typescript-eslint/no-explicit-any */
import {
  useEffect,
  useId,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";

import { cn } from "../lib/utils";
import {
  Portal,
  useBodyScrollLock,
  useEscape,
  useFocusTrap,
} from "../lib/floating";
import { XIcon } from "./icons";

export interface DrawerProps {
  open?: boolean;
  visible?: boolean;
  onClose?: (event?: unknown) => void;
  title?: ReactNode;
  children?: ReactNode;
  footer?: ReactNode;
  extra?: ReactNode;
  width?: number | string;
  height?: number | string;
  placement?: "left" | "right" | "top" | "bottom";
  size?: "default" | "large";
  closable?: boolean;
  mask?: boolean;
  maskClosable?: boolean;
  keyboard?: boolean;
  destroyOnClose?: boolean;
  /** antd ≥5.25 rename of `destroyOnClose`. */
  destroyOnHidden?: boolean;
  forceRender?: boolean;
  zIndex?: number;
  className?: string;
  rootClassName?: string;
  style?: CSSProperties;
  bodyStyle?: CSSProperties;
  headerStyle?: CSSProperties;
  footerStyle?: CSSProperties;
  styles?: {
    body?: CSSProperties;
    header?: CSSProperties;
    footer?: CSSProperties;
    mask?: CSSProperties;
    content?: CSSProperties;
    wrapper?: CSSProperties;
  };
  classNames?: {
    body?: string;
    header?: string;
    footer?: string;
    mask?: string;
    content?: string;
    wrapper?: string;
  };
  loading?: boolean;
  afterOpenChange?: (open: boolean) => void;
  getContainer?: unknown;
  [key: string]: any;
}

export function Drawer({
  open,
  visible,
  onClose,
  title,
  children,
  footer,
  extra,
  width = 480,
  height = 360,
  placement = "right",
  size = "default",
  closable = true,
  mask = true,
  maskClosable = true,
  keyboard = true,
  destroyOnClose = false,
  destroyOnHidden,
  forceRender = false,
  zIndex = 1000,
  className,
  rootClassName,
  style,
  bodyStyle,
  headerStyle,
  footerStyle,
  styles,
  classNames,
  loading,
  afterOpenChange,
  getContainer: _getContainer,
  ...rest
}: DrawerProps) {
  const isOpen = open ?? visible ?? false;
  const [mounted, setMounted] = useState(isOpen);
  const [entered, setEntered] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);
  // Dialogs need an accessible name; antd linked it to the rendered title.
  const autoId = useId();
  const titleId = title ? `octop-drawer-title-${autoId}` : undefined;
  // The panel already unmounts on close, so these need no extra work.
  void destroyOnClose;
  void destroyOnHidden;

  useEffect(() => {
    if (isOpen) {
      setMounted(true);
      const raf = requestAnimationFrame(() => setEntered(true));
      return () => cancelAnimationFrame(raf);
    }
    setEntered(false);
    const timer = setTimeout(() => {
      setMounted(false);
      afterOpenChange?.(false);
    }, 200);
    return () => clearTimeout(timer);
  }, [isOpen, afterOpenChange]);

  useBodyScrollLock(mounted);
  useFocusTrap(panelRef, isOpen);
  // The mask closes on click; Escape is handled separately so a dropdown
  // portalled into <body> does not count as "outside" and close the drawer.
  useEscape(() => {
    if (keyboard) onClose?.();
  }, isOpen && keyboard);

  if (!mounted && !forceRender) return null;

  const resolvedWidth =
    typeof width === "number"
      ? size === "large"
        ? Math.max(width, 736)
        : width
      : width;
  const resolvedHeight = typeof height === "number" ? height : height;

  const panelClass = cn(
    "octop-drawer",
    `octop-drawer-${placement}`,
    "absolute flex flex-col bg-background text-popover-foreground shadow-lg outline-none transition-transform duration-200 ease-out",
    placement === "right" && "inset-y-0 right-0 border-l border-border",
    placement === "left" && "inset-y-0 left-0 border-r border-border",
    placement === "top" && "inset-x-0 top-0 border-b border-border",
    placement === "bottom" && "inset-x-0 bottom-0 border-t border-border",
    entered
      ? "translate-x-0 translate-y-0"
      : placement === "right"
      ? "translate-x-full"
      : placement === "left"
      ? "-translate-x-full"
      : placement === "top"
      ? "-translate-y-full"
      : "translate-y-full",
    className,
    classNames?.content,
  );

  return (
    <Portal>
      <div
        className={cn(
          "fixed inset-0",
          // A force-rendered drawer keeps its DOM while closed; without this
          // the invisible container would swallow clicks across the page.
          !isOpen && "pointer-events-none",
          rootClassName,
          classNames?.wrapper,
        )}
        style={{ zIndex, ...styles?.wrapper }}
        role="presentation"
      >
        {mask ? (
          <div
            onClick={() => {
              if (maskClosable) onClose?.();
            }}
            className={cn(
              "absolute inset-0 bg-black/45 backdrop-blur-[1px] transition-opacity duration-200",
              entered ? "opacity-100" : "pointer-events-none opacity-0",
              classNames?.mask,
            )}
            style={styles?.mask}
          />
        ) : null}
        <div
          ref={panelRef}
          role="dialog"
          // Closed-but-mounted panels must stay out of the a11y tree.
          aria-hidden={isOpen ? undefined : true}
          aria-labelledby={titleId}
          aria-modal={isOpen ? true : undefined}
          tabIndex={-1}
          className={panelClass}
          style={{
            width:
              placement === "left" || placement === "right"
                ? resolvedWidth
                : "100%",
            height:
              placement === "top" || placement === "bottom"
                ? resolvedHeight
                : "100%",
            maxWidth: "100vw",
            ...style,
            ...styles?.content,
          }}
          {...rest}
        >
          <div
            className={cn(
              "octop-drawer-header",
              "flex shrink-0 items-center justify-between gap-3 border-b px-6 py-4",
              classNames?.header,
            )}
            style={{ ...headerStyle, ...styles?.header }}
          >
            <div
              id={titleId}
              className="min-w-0 truncate text-base font-semibold leading-none text-foreground"
            >
              {title}
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {extra}
              {closable ? (
                <button
                  type="button"
                  aria-label="Close"
                  onClick={() => onClose?.()}
                  className="octop-drawer-close flex size-7 items-center justify-center rounded-sm text-muted-foreground opacity-70 transition-opacity hover:opacity-100 focus-visible:ring-[3px] focus-visible:ring-ring/50"
                >
                  <XIcon className="size-4" />
                </button>
              ) : null}
            </div>
          </div>
          <div
            className={cn(
              "octop-drawer-body",
              "min-h-0 flex-1 overflow-y-auto px-6 py-4 text-sm",
              classNames?.body,
            )}
            style={{ ...bodyStyle, ...styles?.body }}
          >
            {loading ? (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                Loading…
              </div>
            ) : (
              children
            )}
          </div>
          {footer ? (
            <div
              className={cn(
                "octop-drawer-footer",
                "flex shrink-0 items-center justify-end gap-2 border-t px-6 py-4",
                classNames?.footer,
              )}
              style={{ ...footerStyle, ...styles?.footer }}
            >
              {footer}
            </div>
          ) : null}
        </div>
      </div>
    </Portal>
  );
}

export default Drawer;
