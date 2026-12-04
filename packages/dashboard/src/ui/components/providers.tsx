/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";

import { Modal, ModalProvider } from "./modal";
import { NotificationHost, Toaster, message, notification } from "./toast";

/* ------------------------------- ConfigProvider ---------------------------- */

export interface ConfigProviderProps {
  children?: ReactNode;
  theme?: Record<string, unknown>;
  locale?: unknown;
  prefixCls?: string;
  componentSize?: "small" | "middle" | "large";
  direction?: "ltr" | "rtl";
  getPopupContainer?: (node: HTMLElement) => HTMLElement;
  spin?: { indicator?: ReactNode };
  [key: string]: any;
}

/**
 * Kept for API compatibility. Design tokens now live in CSS custom properties
 * (`--fn-*`), so the provider passes children through and only maps the few
 * tokens that still have a runtime effect: writing direction and the stacking
 * base popups use (`theme.token.zIndexPopupBase`), which matters when an app
 * nests its controls inside a host that stacks above them.
 */
export function ConfigProvider({
  children,
  theme,
  direction = "ltr",
  componentSize,
  ...rest
}: ConfigProviderProps) {
  useEffect(() => {
    if (direction) document.documentElement.dir = direction;
  }, [direction]);
  const popupZIndex = (
    theme?.token as { zIndexPopupBase?: unknown } | undefined
  )?.zIndexPopupBase;
  useEffect(() => {
    if (typeof popupZIndex !== "number") return;
    const root = document.documentElement;
    root.style.setProperty("--octop-popup-z-index", String(popupZIndex));
    return () => {
      root.style.removeProperty("--octop-popup-z-index");
    };
  }, [popupZIndex]);
  void componentSize;
  void rest;
  return <>{children}</>;
}

/* ------------------------------------ App ---------------------------------- */

export interface AppProps {
  children?: ReactNode;
  message?: Record<string, unknown>;
  notification?: Record<string, unknown>;
  [key: string]: any;
}

export function App({ children }: AppProps) {
  return (
    <ModalProvider>
      <Toaster />
      <NotificationHost />
      {children}
    </ModalProvider>
  );
}

App.useApp = function useApp() {
  return { message, modal: Modal, notification };
};

/* ----------------------------------- theme --------------------------------- */

export interface ThemeToken {
  colorBgMask: string;
  colorBgContainer: string;
  colorBgElevated: string;
  colorBgLayout: string;
  colorText: string;
  colorTextSecondary: string;
  colorTextTertiary: string;
  colorBorder: string;
  colorBorderSecondary: string;
  colorPrimary: string;
  colorSuccess: string;
  colorWarning: string;
  colorError: string;
  borderRadius: number;
  paddingXS: number;
  paddingSM: number;
  padding: number;
  paddingLG: number;
  margin: number;
  fontSize: number;
  [key: string]: any;
}

function readVar(name: string, fallback: string) {
  if (typeof window === "undefined") return fallback;
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim();
  return value || fallback;
}

export const theme = {
  useToken: (): { token: ThemeToken } => {
    const [, forceRender] = useState(0);
    useEffect(() => {
      const observer = new MutationObserver(() =>
        forceRender((count) => count + 1),
      );
      observer.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["data-theme", "data-palette"],
      });
      return () => observer.disconnect();
    }, []);
    const token: ThemeToken = {
      colorBgMask: "rgba(0,0,0,0.5)",
      colorBgContainer: readVar("--card", "#ffffff"),
      colorBgElevated: readVar("--popover", "#ffffff"),
      colorBgLayout: readVar("--background", "#ffffff"),
      colorText: readVar("--foreground", "#262626"),
      colorTextSecondary: readVar("--fn-text-secondary", "#525252"),
      colorTextTertiary: readVar("--muted-foreground", "#676767"),
      colorBorder: readVar("--border", "rgba(0, 0, 0, 0.08)"),
      colorBorderSecondary: readVar("--fn-border-secondary", "rgba(0, 0, 0, 0.06)"),
      colorPrimary: readVar("--primary", "#262626"),
      colorSuccess: readVar("--success", "#10b981"),
      colorWarning: readVar("--warning", "#f59e0b"),
      colorError: readVar("--destructive", "#ef4444"),
      borderRadius: 10,
      paddingXS: 8,
      paddingSM: 12,
      padding: 16,
      paddingLG: 24,
      margin: 16,
      fontSize: 14,
    };
    return { token };
  },
  defaultAlgorithm: "default",
  darkAlgorithm: "dark",
  compactAlgorithm: "compact",
};

/* ----------------------------------- misc ---------------------------------- */

export function GlobalStyle({ children }: { children?: ReactNode }) {
  return <>{children}</>;
}

export type CSSPropertiesToken = CSSProperties;
