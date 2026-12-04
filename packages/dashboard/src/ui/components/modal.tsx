/* eslint-disable @typescript-eslint/no-explicit-any */
import {
  createContext,
  useContext,
  useEffect,
  useId,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";

import { cn } from "../lib/utils";
import { flushSync } from "react-dom";
import { createRoot, type Root } from "react-dom/client";
import {
  Portal,
  useBodyScrollLock,
  useEscape,
  useFocusTrap,
} from "../lib/floating";
import { Button, type ButtonProps } from "./button";
import { XIcon } from "./icons";

/* -------------------------------------------------------------------------- */
/*                                  component                                 */
/* -------------------------------------------------------------------------- */

export interface ModalProps {
  open?: boolean;
  visible?: boolean;
  title?: ReactNode;
  children?: ReactNode;
  footer?: ReactNode | null;
  okText?: ReactNode;
  cancelText?: ReactNode;
  onOk?: (event?: unknown) => void | Promise<unknown>;
  onCancel?: (event?: unknown) => void;
  afterClose?: () => void;
  confirmLoading?: boolean;
  okButtonProps?: ButtonProps;
  cancelButtonProps?: ButtonProps;
  width?: number | string;
  centered?: boolean;
  closable?: boolean;
  maskClosable?: boolean;
  keyboard?: boolean;
  destroyOnClose?: boolean;
  destroyOnHidden?: boolean;
  forceRender?: boolean;
  mask?: boolean;
  zIndex?: number;
  className?: string;
  rootClassName?: string;
  style?: CSSProperties;
  styles?: {
    body?: CSSProperties;
    header?: CSSProperties;
    footer?: CSSProperties;
    content?: CSSProperties;
    mask?: CSSProperties;
  };
  classNames?: {
    body?: string;
    header?: string;
    footer?: string;
    content?: string;
    mask?: string;
  };
  loading?: boolean;
  getContainer?: unknown;
  [key: string]: any;
}

function ModalComponent({
  open,
  visible,
  title,
  children,
  footer,
  okText = "OK",
  cancelText = "Cancel",
  onOk,
  onCancel,
  afterClose,
  confirmLoading,
  okButtonProps,
  cancelButtonProps,
  width = 520,
  centered = true,
  closable = true,
  maskClosable = true,
  keyboard = true,
  destroyOnClose,
  destroyOnHidden,
  forceRender,
  mask = true,
  zIndex = 1000,
  className,
  rootClassName,
  style,
  styles,
  classNames,
  loading,
  getContainer: _getContainer,
  ...rest
}: ModalProps) {
  const isOpen = open ?? visible ?? false;
  const panelRef = useRef<HTMLDivElement>(null);
  const [mounted, setMounted] = useState(isOpen);
  const [entered, setEntered] = useState(false);
  const [busy, setBusy] = useState(false);
  // A dialog needs an accessible name; antd derived it from the title.
  const autoId = useId();
  const titleId =
    title !== undefined ? `octop-modal-title-${autoId}` : undefined;

  useEffect(() => {
    if (isOpen) {
      setMounted(true);
      const raf = requestAnimationFrame(() => setEntered(true));
      return () => cancelAnimationFrame(raf);
    }
    setEntered(false);
    const timer = setTimeout(() => {
      setMounted(false);
      afterClose?.();
    }, 180);
    return () => clearTimeout(timer);
  }, [isOpen, afterClose]);

  useBodyScrollLock(mounted);
  useFocusTrap(panelRef, isOpen);
  // The mask closes on click; Escape is handled separately so a dropdown
  // portalled into <body> does not count as "outside" and close the dialog.
  useEscape(() => {
    if (keyboard) onCancel?.();
  }, isOpen && keyboard);

  if (!mounted && !forceRender) return null;

  const handleOk = async () => {
    const result = onOk?.();
    if (result && typeof (result as Promise<unknown>).then === "function") {
      setBusy(true);
      try {
        await result;
      } finally {
        setBusy(false);
      }
    }
  };

  const defaultFooter =
    footer === undefined ? (
      <>
        <Button onClick={() => onCancel?.()} {...cancelButtonProps}>
          {cancelText}
        </Button>
        <Button
          type="primary"
          loading={confirmLoading || busy || loading}
          onClick={() => void handleOk()}
          {...okButtonProps}
        >
          {okText}
        </Button>
      </>
    ) : (
      footer
    );

  return (
    <Portal>
      <div
        className={cn("fixed inset-0 overflow-y-auto", rootClassName)}
        style={{ zIndex }}
        role="presentation"
      >
        {mask ? (
          <div
            onClick={() => {
              if (maskClosable) onCancel?.();
            }}
            className={cn(
              "fixed inset-0 bg-black/50 transition-opacity duration-150",
              entered ? "opacity-100" : "opacity-0",
              classNames?.mask,
            )}
            style={styles?.mask}
          />
        ) : null}
        <div
          className={cn(
            "relative flex min-h-full items-center justify-center p-4",
            !centered && "items-start pt-[8vh]",
          )}
        >
          <div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            // While the exit transition plays the panel is still in the DOM but
            // no longer a usable dialog — keep it out of the a11y tree so
            // queries (and screen readers) do not see a closed dialog.
            aria-hidden={isOpen ? undefined : true}
            aria-labelledby={titleId}
            tabIndex={-1}
            className={cn(
              "relative flex w-full flex-col gap-4 rounded-lg border border-border bg-background p-6 text-foreground shadow-lg outline-none transition-all duration-150",
              entered
                ? "translate-y-0 scale-100 opacity-100"
                : "translate-y-2 scale-[0.98] opacity-0",
              className,
              classNames?.content,
            )}
            style={{
              maxWidth: typeof width === "number" ? width : width,
              maxHeight: "calc(100vh - 64px)",
              ...style,
              ...styles?.content,
            }}
            {...rest}
          >
            {title !== undefined || closable ? (
              <div
                className={cn(
                  "flex items-start justify-between gap-4",
                  classNames?.header,
                )}
                style={styles?.header}
              >
                <div
                  id={titleId}
                  className="min-w-0 text-lg font-semibold leading-none text-foreground"
                >
                  {title}
                </div>
                {closable ? (
                  <button
                    type="button"
                    aria-label="Close"
                    onClick={() => onCancel?.()}
                    className="flex size-7 shrink-0 items-center justify-center rounded-xs text-muted-foreground opacity-70 transition-opacity hover:opacity-100 focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
                  >
                    <XIcon className="size-4" />
                  </button>
                ) : null}
              </div>
            ) : null}
            <div
              className={cn(
                "min-h-0 flex-1 overflow-y-auto text-sm text-foreground",
                classNames?.body,
              )}
              style={styles?.body}
            >
              {children}
            </div>
            {defaultFooter ? (
              <div
                className={cn(
                  "flex flex-col-reverse gap-2 sm:flex-row sm:justify-end",
                  classNames?.footer,
                )}
                style={styles?.footer}
              >
                {defaultFooter}
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </Portal>
  );
}

/* -------------------------------------------------------------------------- */
/*                              imperative host                               */
/* -------------------------------------------------------------------------- */

export interface ModalFuncProps
  extends Omit<ModalProps, "open" | "onOk" | "onCancel"> {
  content?: ReactNode;
  icon?: ReactNode;
  type?: "info" | "success" | "error" | "warning" | "confirm";
  onOk?: (...args: unknown[]) => void | Promise<unknown>;
  onCancel?: (...args: unknown[]) => void;
  okType?: "primary" | "default" | "dashed" | "link" | "text" | "danger";
  okButtonProps?: ButtonProps;
  cancelButtonProps?: ButtonProps;
  autoFocusButton?: "ok" | "cancel" | null;
  afterClose?: () => void;
}

interface ConfirmEntry extends ModalFuncProps {
  id: string;
  open: boolean;
}

type Listener = () => void;
let entries: ConfirmEntry[] = [];
const listeners = new Set<Listener>();
let seed = 0;

function publish() {
  listeners.forEach((listener) => listener());
}

/**
 * antd's static methods render their own container, so they work before (or
 * without) a provider. Mirror that: when no `<ModalProvider>` is mounted, spin
 * up a detached root on first use.
 */
let standaloneRoot: Root | null = null;

function ensureConfirmHost() {
  if (typeof document === "undefined") return;
  if (listeners.size > 0 || standaloneRoot) return;
  const host = document.createElement("div");
  host.setAttribute("data-octop-confirm-host", "");
  document.body.appendChild(host);
  standaloneRoot = createRoot(host);
  // Render synchronously so a confirm issued from an event handler paints in
  // the same tick (tests and imperative flows rely on that).
  flushSync(() => standaloneRoot!.render(<ConfirmHost />));
}

function closeEntry(id: string) {
  const target = entries.find((item) => item.id === id);
  entries = entries.map((item) =>
    item.id === id ? { ...item, open: false } : item,
  );
  publish();
  setTimeout(() => {
    entries = entries.filter((item) => item.id !== id);
    publish();
    target?.afterClose?.();
  }, 220);
}

function openConfirm(config: ModalFuncProps): {
  destroy: () => void;
  update: (next: Partial<ModalFuncProps>) => void;
} {
  const id = `confirm-${++seed}`;
  const entry: ConfirmEntry = { ...config, id, open: true };
  entries = [...entries, entry];
  ensureConfirmHost();
  publish();
  return {
    destroy: () => closeEntry(id),
    update: (next) => {
      entries = entries.map((item) =>
        item.id === id ? { ...item, ...next } : item,
      );
      publish();
    },
  };
}

const icons = {
  info: "text-info",
  success: "text-success",
  error: "text-destructive",
  warning: "text-warning",
  confirm: "text-warning",
};

function ConfirmHost() {
  const [, forceRender] = useState(0);
  useEffect(() => {
    const listener = () => forceRender((count) => count + 1);
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  }, []);

  return (
    <>
      {entries.map((entry) => (
        <Modal
          key={entry.id}
          open={entry.open}
          title={entry.title}
          width={entry.width ?? 416}
          centered={entry.centered ?? true}
          closable={entry.closable ?? false}
          maskClosable={entry.maskClosable ?? false}
          zIndex={1100}
          className={entry.className}
          // A caller-supplied footer replaces the ok/cancel pair, exactly like
          // antd's `Modal.confirm({ footer })`.
          footer={entry.footer}
          okText={entry.okText ?? "OK"}
          cancelText={entry.cancelText ?? "Cancel"}
          okButtonProps={{
            type:
              entry.okType === "danger" ? "primary" : entry.okType ?? "primary",
            danger: entry.okType === "danger",
            ...entry.okButtonProps,
          }}
          cancelButtonProps={entry.cancelButtonProps}
          onOk={async () => {
            try {
              await entry.onOk?.();
              closeEntry(entry.id);
            } catch {
              /* keep the dialog open when the action fails */
            }
          }}
          onCancel={() => {
            entry.onCancel?.();
            closeEntry(entry.id);
          }}
        >
          <div className="flex gap-3 py-1">
            {entry.icon ?? entry.type ? (
              <span
                className={cn(
                  "mt-0.5 shrink-0 [&_svg]:size-5",
                  icons[entry.type ?? "confirm"],
                )}
              >
                {entry.icon}
              </span>
            ) : null}
            <div className="min-w-0 flex-1 text-sm text-muted-foreground">
              {entry.content ?? entry.children}
            </div>
          </div>
        </Modal>
      ))}
    </>
  );
}

export const modal = {
  confirm: (config: ModalFuncProps) =>
    openConfirm({ ...config, type: config.type ?? "confirm" }),
  info: (config: ModalFuncProps) =>
    openConfirm({ ...config, type: "info", footer: config.footer ?? null }),
  success: (config: ModalFuncProps) =>
    openConfirm({ ...config, type: "success", footer: config.footer ?? null }),
  error: (config: ModalFuncProps) =>
    openConfirm({ ...config, type: "error", footer: config.footer ?? null }),
  warning: (config: ModalFuncProps) =>
    openConfirm({ ...config, type: "warning" }),
  destroyAll: () => {
    entries = [];
    publish();
  },
  useModal: () => [modal, null] as const,
  useModalContext: () => modal,
};

export function ModalProvider({ children }: { children: ReactNode }) {
  return (
    <>
      {children}
      <ConfirmHost />
    </>
  );
}

export function useModalApi() {
  return modal;
}

const ModalContext = createContext(modal);
export const useModal = () => useContext(ModalContext);

export const Modal = Object.assign(ModalComponent, {
  confirm: modal.confirm,
  info: modal.info,
  success: modal.success,
  error: modal.error,
  warning: modal.warning,
  destroyAll: modal.destroyAll,
  useModal: modal.useModal,
});

export default Modal;
