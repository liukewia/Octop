/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";

import { cn } from "../lib/utils";
import {
  CircleAlertIcon,
  CircleCheckIcon,
  InfoIcon,
  LoadingIcon,
  TriangleAlertIcon,
  XIcon,
} from "./icons";

/* ---------------------------------- Alert ---------------------------------- */

const alertStyles: Record<string, string> = {
  success: "border-border bg-card text-card-foreground",
  info: "border-border bg-card text-card-foreground",
  warning: "border-border bg-card text-card-foreground",
  error: "border-destructive/50 bg-card text-destructive",
};

const alertIcons: Record<string, ReactNode> = {
  success: (
    <CircleCheckIcon className="size-4 text-emerald-600 dark:text-emerald-400" />
  ),
  info: <InfoIcon className="size-4 text-sky-600 dark:text-sky-400" />,
  warning: (
    <TriangleAlertIcon className="size-4 text-amber-600 dark:text-amber-400" />
  ),
  error: <CircleAlertIcon className="size-4 text-destructive" />,
};

export function Alert({
  type = "info",
  message,
  description,
  showIcon = false,
  icon,
  closable,
  onClose,
  action,
  banner,
  style,
  className,
  ...rest
}: {
  type?: "success" | "info" | "warning" | "error";
  message?: ReactNode;
  description?: ReactNode;
  showIcon?: boolean;
  icon?: ReactNode;
  closable?: boolean;
  onClose?: () => void;
  action?: ReactNode;
  banner?: boolean;
  style?: CSSProperties;
  className?: string;
  [key: string]: any;
}) {
  const [closed, setClosed] = useState(false);
  if (closed) return null;
  return (
    <div
      role="alert"
      className={cn(
        "flex w-full items-start gap-3 rounded-lg border px-4 py-3 text-sm",
        alertStyles[type],
        banner && "rounded-none border-x-0",
        className,
      )}
      style={style}
      {...rest}
    >
      {showIcon || icon ? (
        <span className="mt-0.5 shrink-0">{icon ?? alertIcons[type]}</span>
      ) : null}
      <div className="min-w-0 flex-1">
        {message ? (
          <div className="font-medium leading-tight tracking-tight">
            {message}
          </div>
        ) : null}
        {description ? (
          <div
            className={cn(
              "mt-1 text-sm leading-relaxed",
              type === "error"
                ? "text-destructive/90"
                : "text-muted-foreground",
            )}
          >
            {description}
          </div>
        ) : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
      {closable ? (
        <button
          type="button"
          aria-label="close"
          onClick={() => {
            setClosed(true);
            onClose?.();
          }}
          className="mt-0.5 flex size-4 shrink-0 items-center justify-center rounded text-current/70 hover:bg-black/10"
        >
          <XIcon className="size-3" />
        </button>
      ) : null}
    </div>
  );
}

/* ---------------------------------- Spin ----------------------------------- */

export function Spin({
  spinning = true,
  size = "default",
  tip,
  delay,
  indicator,
  children,
  fullscreen,
  className,
  style,
  ...rest
}: {
  spinning?: boolean;
  size?: "small" | "default" | "large";
  tip?: ReactNode;
  delay?: number;
  indicator?: ReactNode;
  children?: ReactNode;
  fullscreen?: boolean;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  const [show, setShow] = useState(spinning && !delay);

  useEffect(() => {
    if (!spinning) {
      setShow(false);
      return;
    }
    if (!delay) {
      setShow(true);
      return;
    }
    const timer = setTimeout(() => setShow(true), delay);
    return () => clearTimeout(timer);
  }, [spinning, delay]);

  const px = size === "small" ? 16 : size === "large" ? 30 : 20;
  const spinner = (
    <span className="flex flex-col items-center gap-2">
      {indicator ?? (
        <LoadingIcon
          className="animate-spin text-muted-foreground"
          // width is set through the wrapper to honour antd sizes
        />
      )}
      {tip ? (
        <span className="text-xs text-muted-foreground">{tip}</span>
      ) : null}
    </span>
  );

  if (!children) {
    if (!spinning) return null;
    return (
      <span
        data-slot="spin"
        className={cn(
          "inline-flex items-center justify-center",
          fullscreen && "fixed inset-0 z-[1500] bg-background/60",
          className,
        )}
        style={style}
        {...rest}
      >
        <span style={{ width: px, height: px, display: "inline-flex" }}>
          {indicator ?? (
            <LoadingIcon className="size-full animate-spin text-muted-foreground" />
          )}
        </span>
        {tip ? (
          <span className="ml-2 text-xs text-muted-foreground">{tip}</span>
        ) : null}
      </span>
    );
  }

  return (
    <div
      data-slot="spin"
      className={cn("relative", className)}
      style={style}
      {...rest}
    >
      <div
        className={cn(
          "transition-opacity",
          show && "pointer-events-none opacity-50",
        )}
      >
        {children}
      </div>
      {show ? (
        <div className="absolute inset-0 z-10 flex items-center justify-center">
          <span style={{ width: px, height: px, display: "inline-flex" }}>
            {indicator ?? (
              <LoadingIcon className="size-full animate-spin text-muted-foreground" />
            )}
          </span>
        </div>
      ) : null}
      {spinner ? null : null}
    </div>
  );
}

/* --------------------------------- Skeleton -------------------------------- */

const shimmer = "animate-pulse rounded-md bg-accent";

export function Skeleton({
  active,
  loading = true,
  avatar,
  title,
  paragraph,
  round,
  children,
  className,
  style,
  ...rest
}: {
  active?: boolean;
  loading?: boolean;
  avatar?:
    | boolean
    | { size?: number | "small" | "large"; shape?: "circle" | "square" };
  title?: boolean | { width?: number | string };
  paragraph?:
    | boolean
    | { rows?: number; width?: number | string | Array<number | string> };
  round?: boolean;
  children?: ReactNode;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  if (!loading && children) return <>{children}</>;
  const avatarSize =
    typeof avatar === "object" && avatar?.size
      ? avatar.size === "large"
        ? 48
        : avatar.size === "small"
        ? 28
        : Number(avatar.size) || 36
      : 36;
  const rows = typeof paragraph === "object" ? paragraph.rows ?? 3 : 3;
  const widths =
    typeof paragraph === "object" && Array.isArray(paragraph.width)
      ? paragraph.width
      : [];

  return (
    <div className={cn("flex w-full gap-3", className)} style={style} {...rest}>
      {avatar ? (
        <div
          className={cn(
            shimmer,
            (typeof avatar === "object" && avatar.shape === "square") || round
              ? "rounded-md"
              : "rounded-full",
          )}
          style={{ width: avatarSize, height: avatarSize }}
        />
      ) : null}
      <div className="min-w-0 flex-1">
        {title !== false ? (
          <div
            className={shimmer}
            style={{
              width:
                typeof title === "object" && title?.width ? title.width : "38%",
              height: 14,
            }}
          />
        ) : null}
        {paragraph !== false ? (
          <div className="mt-3 flex flex-col gap-2">
            {Array.from({ length: rows }).map((_, index) => (
              <div
                key={index}
                className={shimmer}
                style={{
                  height: 12,
                  width: widths[index] ?? (index === rows - 1 ? "60%" : "100%"),
                }}
              />
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}

Skeleton.Button = function SkeletonButton({
  active,
  size = "default",
  block,
  className,
  style,
}: {
  active?: boolean;
  size?: "small" | "default" | "large";
  block?: boolean;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  void active;
  return (
    <span
      className={cn(
        shimmer,
        block ? "block w-full" : "inline-block",
        className,
      )}
      style={{
        height: size === "small" ? 32 : size === "large" ? 40 : 36,
        width: block ? undefined : 88,
        ...style,
      }}
    />
  );
};

Skeleton.Avatar = function SkeletonAvatar({ size = 36 }: { size?: number }) {
  return (
    <span
      className={cn(shimmer, "inline-block rounded-full")}
      style={{ width: size, height: size }}
    />
  );
};

Skeleton.Input = function SkeletonInput({
  block,
  active,
  size,
  className,
  style,
}: {
  block?: boolean;
  active?: boolean;
  size?: "small" | "default" | "large";
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  void active;
  const height = size === "small" ? 32 : size === "large" ? 40 : 36;
  return (
    <span
      className={cn(
        shimmer,
        block ? "block w-full" : "inline-block",
        className,
      )}
      style={{ height, width: block ? undefined : 160, ...style }}
    />
  );
};

Skeleton.Image = function SkeletonImage() {
  return (
    <span
      className={cn(shimmer, "inline-block")}
      style={{ height: 96, width: 96 }}
    />
  );
};

Skeleton.Node = function SkeletonNode({
  children,
  style,
}: {
  children?: ReactNode;
  style?: CSSProperties;
}) {
  return (
    <span
      className={cn(shimmer, "inline-flex items-center justify-center")}
      style={{ height: 96, width: 96, ...style }}
    >
      {children}
    </span>
  );
};

/* --------------------------------- Progress -------------------------------- */

export function Progress({
  percent = 0,
  type = "line",
  status,
  strokeColor,
  trailColor,
  showInfo = true,
  format,
  size,
  strokeWidth,
  steps,
  className,
  style,
  ...rest
}: {
  percent?: number;
  type?: "line" | "circle" | "dashboard";
  status?: "success" | "exception" | "normal" | "active";
  strokeColor?: string;
  trailColor?: string;
  showInfo?: boolean;
  format?: (percent?: number) => ReactNode;
  size?: "default" | "small" | number | [number, number];
  strokeWidth?: number;
  steps?: number;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  const value = Math.min(100, Math.max(0, percent));
  const fillClass =
    status === "exception"
      ? "bg-destructive"
      : status === "success" || value >= 100
      ? "bg-emerald-500"
      : "bg-primary";
  const strokeToken =
    strokeColor ??
    (status === "exception"
      ? "var(--destructive)"
      : status === "success" || value >= 100
      ? "var(--color-success)"
      : "var(--primary)");
  const label = format ? format(percent) : `${Math.floor(value)}%`;

  if (type === "circle" || type === "dashboard") {
    const dim = typeof size === "number" ? size : size === "small" ? 56 : 96;
    const stroke = strokeWidth ?? 8;
    const radius = (dim - stroke) / 2;
    const circumference = 2 * Math.PI * radius;
    return (
      <span
        className={cn("inline-flex items-center justify-center", className)}
        style={{ width: dim, height: dim, ...style }}
        {...rest}
      >
        <svg width={dim} height={dim} className="-rotate-90">
          <circle
            cx={dim / 2}
            cy={dim / 2}
            r={radius}
            fill="none"
            stroke={trailColor ?? "var(--muted)"}
            strokeWidth={stroke}
          />
          <circle
            cx={dim / 2}
            cy={dim / 2}
            r={radius}
            fill="none"
            stroke={strokeToken}
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - value / 100)}
            style={{ transition: "stroke-dashoffset 0.3s ease" }}
          />
        </svg>
        {showInfo ? (
          <span className="absolute text-xs tabular-nums text-muted-foreground">
            {label}
          </span>
        ) : null}
      </span>
    );
  }

  if (steps) {
    const filled = Math.round((value / 100) * steps);
    return (
      <div
        className={cn("flex w-full items-center gap-1", className)}
        style={style}
        {...rest}
      >
        {Array.from({ length: steps }).map((_, index) => (
          <span
            key={index}
            className={cn(
              "h-1.5 flex-1 rounded-full",
              index < filled
                ? !strokeColor && fillClass
                : !trailColor && "bg-primary/20",
            )}
            style={
              index < filled
                ? strokeColor
                  ? { background: strokeColor }
                  : undefined
                : trailColor
                ? { background: trailColor }
                : undefined
            }
          />
        ))}
        {showInfo ? (
          <span className="ml-2 text-xs tabular-nums text-muted-foreground">
            {label}
          </span>
        ) : null}
      </div>
    );
  }

  const height = size === "small" ? 4 : typeof size === "number" ? size : 8;
  return (
    <div
      className={cn("flex w-full items-center gap-2", className)}
      style={style}
      {...rest}
    >
      <div
        className={cn(
          "relative w-full overflow-hidden rounded-full",
          !trailColor && "bg-primary/20",
        )}
        style={{
          height,
          ...(trailColor ? { background: trailColor } : undefined),
        }}
      >
        <div
          className={cn(
            "h-full rounded-full transition-[width] duration-300",
            !strokeColor && fillClass,
          )}
          style={{
            width: `${value}%`,
            ...(strokeColor ? { background: strokeColor } : undefined),
          }}
        />
      </div>
      {showInfo ? (
        <span className="shrink-0 text-xs tabular-nums text-muted-foreground">
          {label}
        </span>
      ) : null}
    </div>
  );
}

/* ---------------------------------- Result --------------------------------- */

const resultIcons: Record<string, ReactNode> = {
  success: <CircleCheckIcon className="size-10 text-success" />,
  error: <CircleAlertIcon className="size-10 text-destructive" />,
  info: <InfoIcon className="size-10 text-info" />,
  warning: <TriangleAlertIcon className="size-10 text-warning" />,
  "404": (
    <span className="text-[40px] font-semibold text-muted-foreground/60">
      404
    </span>
  ),
  "403": (
    <span className="text-[40px] font-semibold text-muted-foreground/60">
      403
    </span>
  ),
  "500": (
    <span className="text-[40px] font-semibold text-muted-foreground/60">
      500
    </span>
  ),
};

export function Result({
  status = "info",
  title,
  subTitle,
  extra,
  icon,
  children,
  className,
  style,
  ...rest
}: {
  status?: "success" | "error" | "info" | "warning" | "404" | "403" | "500";
  title?: ReactNode;
  subTitle?: ReactNode;
  extra?: ReactNode;
  icon?: ReactNode;
  children?: ReactNode;
  className?: string;
  style?: CSSProperties;
  [key: string]: any;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center px-4 py-10 text-center",
        className,
      )}
      style={style}
      {...rest}
    >
      <div className="mb-3 flex items-center justify-center">
        {icon ?? resultIcons[status]}
      </div>
      {title ? (
        <div className="text-lg font-semibold tracking-tight text-foreground">
          {title}
        </div>
      ) : null}
      {subTitle ? (
        <div className="mt-1 max-w-[520px] text-sm leading-5 text-muted-foreground">
          {subTitle}
        </div>
      ) : null}
      {children}
      {extra ? (
        <div className="mt-4 flex items-center gap-2">{extra}</div>
      ) : null}
    </div>
  );
}
