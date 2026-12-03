/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useState, type ReactNode } from "react";

import { cn } from "../lib/utils";
import { Portal } from "../lib/floating";
import {
  CircleAlertIcon,
  CircleCheckIcon,
  InfoIcon,
  LoadingIcon,
  TriangleAlertIcon,
  XIcon,
} from "./icons";

export type MessageType = "success" | "info" | "warning" | "error" | "loading";

export interface MessageConfig {
  key?: string | number;
  content?: ReactNode;
  duration?: number | null;
  type?: MessageType;
  icon?: ReactNode;
  onClose?: () => void;
  className?: string;
  style?: React.CSSProperties;
  onClick?: () => void;
}

interface ToastEntry extends MessageConfig {
  id: string;
  open: boolean;
}

type Listener = () => void;
const listeners = new Set<Listener>();
let toasts: ToastEntry[] = [];
let seed = 0;

function publish() {
  listeners.forEach((listener) => listener());
}

function remove(id: string) {
  const target = toasts.find((entry) => entry.id === id);
  toasts = toasts.filter((entry) => entry.id !== id);
  publish();
  target?.onClose?.();
}

function push(config: MessageConfig | ReactNode): () => void {
  const normalized: MessageConfig =
    typeof config === "object" &&
    config !== null &&
    "content" in (config as MessageConfig)
      ? (config as MessageConfig)
      : { content: config as ReactNode };
  const key =
    normalized.key !== undefined ? String(normalized.key) : `toast-${++seed}`;
  const existing = toasts.find((entry) => entry.id === key);
  if (existing) {
    toasts = toasts.map((entry) =>
      entry.id === key
        ? { ...entry, ...normalized, id: key, open: true }
        : entry,
    );
    publish();
    return () => remove(key);
  }
  const entry: ToastEntry = {
    duration: 3,
    type: "info",
    ...normalized,
    id: key,
    open: true,
  };
  toasts = [...toasts, entry];
  publish();
  if ((entry.duration ?? 3) > 0) {
    window.setTimeout(() => remove(key), (entry.duration ?? 3) * 1000);
  }
  return () => remove(key);
}

function createType(type: MessageType) {
  return (content: ReactNode | MessageConfig, duration?: number) =>
    push(
      typeof content === "object" &&
        content !== null &&
        "content" in (content as MessageConfig)
        ? ({ ...(content as MessageConfig), type } as MessageConfig)
        : ({ content, type, duration } as MessageConfig),
    );
}

export const message = {
  open: (config: MessageConfig) => push(config),
  success: createType("success"),
  info: createType("info"),
  warning: createType("warning"),
  error: createType("error"),
  loading: (content: ReactNode | MessageConfig, duration = 0) =>
    push(
      typeof content === "object" &&
        content !== null &&
        "content" in (content as MessageConfig)
        ? ({ ...(content as MessageConfig), type: "loading" } as MessageConfig)
        : ({ content, type: "loading", duration } as MessageConfig),
    ),
  destroy: (key?: string | number) => {
    if (key === undefined) {
      toasts = [];
      publish();
      return;
    }
    remove(String(key));
  },
  useMessage: () => [message, null] as const,
};

const toastIcon: Record<MessageType, ReactNode> = {
  success: <CircleCheckIcon className="size-4 text-success" />,
  info: <InfoIcon className="size-4 text-info" />,
  warning: <TriangleAlertIcon className="size-4 text-warning" />,
  error: <CircleAlertIcon className="size-4 text-destructive" />,
  loading: (
    <LoadingIcon className="size-4 animate-spin text-muted-foreground" />
  ),
};

export function Toaster() {
  const [, forceRender] = useState(0);
  useEffect(() => {
    const listener = () => forceRender((count) => count + 1);
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  }, []);

  return (
    <Portal>
      <div className="pointer-events-none fixed inset-x-0 top-3 z-[2000] flex flex-col items-center gap-2 px-4">
        {toasts.map((entry) => (
          <div
            key={entry.id}
            role="status"
            onClick={entry.onClick}
            style={entry.style}
            className={cn(
              "pointer-events-auto flex max-w-[min(560px,calc(100vw-32px))] items-center gap-2 rounded-lg border border-border bg-popover px-3 py-2 text-[13px] text-popover-foreground shadow-lg",
              "animate-in",
              entry.className,
            )}
          >
            <span className="shrink-0">
              {entry.icon ?? toastIcon[entry.type ?? "info"]}
            </span>
            <span className="min-w-0 flex-1">{entry.content}</span>
          </div>
        ))}
      </div>
    </Portal>
  );
}

/* ------------------------------- notification ------------------------------ */

export interface NotificationConfig extends MessageConfig {
  message?: ReactNode;
  description?: ReactNode;
  placement?: "topLeft" | "topRight" | "bottomLeft" | "bottomRight";
  btn?: ReactNode;
  closable?: boolean;
  actions?: ReactNode;
  showProgress?: boolean;
  pauseOnHover?: boolean;
  closeIcon?: ReactNode;
  role?: string;
  [key: string]: any;
}

interface NoticeEntry extends NotificationConfig {
  id: string;
  open: boolean;
}

let notices: NoticeEntry[] = [];
const noticeListeners = new Set<Listener>();
let noticeSeed = 0;

function publishNotices() {
  noticeListeners.forEach((listener) => listener());
}

function pushNotice(config: NotificationConfig) {
  const id =
    config.key !== undefined ? String(config.key) : `notice-${++noticeSeed}`;
  const entry: NoticeEntry = {
    duration: 4.5,
    placement: "topRight",
    type: "info",
    ...config,
    id,
    open: true,
  };
  notices = [...notices.filter((item) => item.id !== id), entry];
  publishNotices();
  if ((entry.duration ?? 4.5) > 0) {
    window.setTimeout(
      () => {
        notices = notices.filter((item) => item.id !== id);
        publishNotices();
        entry.onClose?.();
      },
      (entry.duration ?? 4.5) * 1000,
    );
  }
  return () => {
    notices = notices.filter((item) => item.id !== id);
    publishNotices();
  };
}

export const notification = {
  open: (config: NotificationConfig) => pushNotice(config),
  success: (config: NotificationConfig) =>
    pushNotice({ ...config, type: "success" }),
  info: (config: NotificationConfig) => pushNotice({ ...config, type: "info" }),
  warning: (config: NotificationConfig) =>
    pushNotice({ ...config, type: "warning" }),
  error: (config: NotificationConfig) =>
    pushNotice({ ...config, type: "error" }),
  destroy: (key?: string | number) => {
    notices =
      key === undefined
        ? []
        : notices.filter((item) => item.id !== String(key));
    publishNotices();
  },
  useNotification: () => [notification, null] as const,
};

export function NotificationHost() {
  const [, forceRender] = useState(0);
  useEffect(() => {
    const listener = () => forceRender((count) => count + 1);
    noticeListeners.add(listener);
    return () => {
      noticeListeners.delete(listener);
    };
  }, []);

  if (notices.length === 0) return null;

  return (
    <Portal>
      <div className="pointer-events-none fixed right-4 top-4 z-[2000] flex w-[320px] flex-col gap-2">
        {notices.map((entry) => (
          <div
            key={entry.id}
            className="pointer-events-auto rounded-lg border border-border bg-popover p-3 text-popover-foreground shadow-lg animate-in"
          >
            <div className="flex items-start gap-2">
              <span className="mt-0.5 shrink-0">
                {toastIcon[entry.type ?? "info"]}
              </span>
              <div className="min-w-0 flex-1">
                <div className="text-[13px] font-medium">
                  {entry.message ?? entry.content}
                </div>
                {entry.description ? (
                  <div className="mt-0.5 text-[12px] text-muted-foreground">
                    {entry.description}
                  </div>
                ) : null}
                {entry.btn}
              </div>
              <button
                type="button"
                aria-label="close"
                onClick={() => {
                  notices = notices.filter((item) => item.id !== entry.id);
                  publishNotices();
                }}
                className="flex size-5 shrink-0 items-center justify-center rounded text-muted-foreground hover:bg-accent hover:text-foreground"
              >
                <XIcon className="size-3" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </Portal>
  );
}
