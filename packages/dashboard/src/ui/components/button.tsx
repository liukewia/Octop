import {
  forwardRef,
  type AnchorHTMLAttributes,
  type ButtonHTMLAttributes,
  type CSSProperties,
  type MouseEvent,
  type ReactNode,
} from "react";

import { cn } from "../lib/utils";
import { LoadingIcon } from "./icons";

export type ButtonType =
  | "primary"
  | "default"
  | "dashed"
  | "text"
  | "link"
  | "ghost";
export type ButtonSize = "small" | "middle" | "large";

export interface ButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "type" | "color"> {
  type?: ButtonType;
  htmlType?: "button" | "submit" | "reset";
  size?: ButtonSize;
  danger?: boolean;
  ghost?: boolean;
  block?: boolean;
  loading?: boolean | { delay?: number };
  icon?: ReactNode;
  iconPosition?: "start" | "end";
  shape?: "default" | "circle" | "round";
  href?: string;
  target?: string;
  variant?: "outlined" | "borderless" | "solid" | "filled" | "link" | "text";
  color?: string;
  component?: "button" | "a";
  /** Layout compatibility flags that are intentionally ignored. */
  ghostType?: string;
  autoInsertSpace?: boolean;
}

/* shadcn/ui default sizes: `default` h-9 / `sm` h-8 / `lg` h-10, all
   `rounded-md` with `text-sm` (only `sm` drops to `text-xs`). antd's `middle`
   is what callers mean by "no size given". */
const sizeClass: Record<ButtonSize, string> = {
  small: "h-8 gap-1.5 rounded-md px-3 text-xs [&_svg]:size-4",
  middle: "h-9 gap-2 rounded-md px-4 py-2 text-sm [&_svg]:size-4",
  large: "h-10 gap-2 rounded-md px-6 text-sm [&_svg]:size-4",
};

const iconOnlySizeClass: Record<ButtonSize, string> = {
  small: "size-8 px-0",
  middle: "size-9 px-0",
  large: "size-10 px-0",
};

const baseClass =
  "inline-flex shrink-0 cursor-pointer select-none items-center justify-center whitespace-nowrap font-medium outline-none transition-all focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0";

/* `type` keeps antd's vocabulary, but each value now resolves to one of
   shadcn's default variants instead of an antd-flavoured approximation. */
function variantClass(
  type: ButtonType,
  danger: boolean,
  ghost: boolean,
): string {
  if (danger) {
    switch (type) {
      case "primary":
        return "bg-destructive text-white shadow-xs hover:bg-destructive/90 focus-visible:ring-destructive/24 dark:focus-visible:ring-destructive/40";
      case "text":
      case "ghost":
        return "text-destructive hover:bg-destructive/10 focus-visible:ring-destructive/20 dark:focus-visible:ring-destructive/40";
      case "link":
        return "text-destructive underline-offset-4 hover:underline";
      case "dashed":
        return "border border-dashed border-destructive bg-transparent text-destructive shadow-xs hover:bg-destructive/10 focus-visible:ring-destructive/20 dark:focus-visible:ring-destructive/40";
      default:
        return "border border-destructive bg-background text-destructive shadow-xs hover:bg-destructive/10 focus-visible:ring-destructive/20 dark:focus-visible:ring-destructive/40 dark:bg-input/30";
    }
  }
  switch (type) {
    case "primary":
      return "bg-primary text-primary-foreground shadow-xs hover:bg-primary/90";
    case "text":
      return "hover:bg-accent hover:text-accent-foreground dark:hover:bg-accent/50";
    case "ghost":
      return ghost
        ? "border border-input bg-background shadow-xs/5 hover:bg-accent/50 hover:text-accent-foreground dark:bg-input/32 dark:border-input dark:hover:bg-input/48"
        : "hover:bg-accent hover:text-accent-foreground dark:hover:bg-accent/50";
    case "link":
      return "text-primary underline-offset-4 hover:underline";
    case "dashed":
      return "border border-dashed border-input bg-transparent shadow-xs/5 hover:bg-accent/50 hover:text-accent-foreground dark:hover:bg-input/32";
    case "default":
    default:
      return "border border-input bg-background shadow-xs/5 hover:bg-accent/50 hover:text-accent-foreground dark:bg-input/32 dark:border-input dark:hover:bg-input/48";
  }
}

const ButtonBase = forwardRef<
  HTMLButtonElement | HTMLAnchorElement,
  ButtonProps
>(function Button(
  {
    type = "default",
    htmlType = "button",
    size = "middle",
    danger = false,
    ghost = false,
    block = false,
    loading = false,
    icon,
    iconPosition = "start",
    shape = "default",
    href,
    target,
    className,
    style,
    children,
    disabled,
    onClick,
    variant: _variant,
    color: _color,
    component: _component,
    ghostType: _ghostType,
    ...rest
  },
  ref,
) {
  const isLoading = Boolean(loading) && loading !== undefined;
  const hasChildren =
    children !== undefined &&
    children !== null &&
    children !== false &&
    children !== "";
  const iconOnly = Boolean(icon || isLoading) && !hasChildren;
  const classes = cn(
    baseClass,
    sizeClass[size] ?? sizeClass.middle,
    iconOnly &&
      shape !== "circle" &&
      (iconOnlySizeClass[size] ?? iconOnlySizeClass.middle),
    variantClass(type, danger, ghost),
    block && "w-full",
    shape === "circle" && "aspect-square rounded-full px-0",
    shape === "round" && "rounded-full",
    isLoading && "cursor-default",
    className,
  );
  const content = (
    <>
      {isLoading ? (
        // Like antd, the spinner contributes "loading" to the accessible name
        // (`aria-busy` alone tells assistive tech nothing about the state).
        <span role="img" aria-label="loading" className="inline-flex">
          <LoadingIcon className={size === "small" ? "size-3.5" : "size-4"} />
        </span>
      ) : icon && iconPosition === "start" ? (
        <span className="inline-flex items-center">{icon}</span>
      ) : null}
      {children !== undefined && children !== null ? (
        <span className="inline-flex items-center">{children}</span>
      ) : null}
      {!isLoading && icon && iconPosition === "end" ? (
        <span className="inline-flex items-center">{icon}</span>
      ) : null}
    </>
  );

  if (href) {
    return (
      <a
        ref={ref as React.Ref<HTMLAnchorElement>}
        href={href}
        target={target}
        className={classes}
        style={style as CSSProperties}
        onClick={(event: MouseEvent<HTMLAnchorElement>) => {
          if (disabled || isLoading) {
            event.preventDefault();
            return;
          }
          onClick?.(event as unknown as MouseEvent<HTMLButtonElement>);
        }}
        aria-disabled={disabled || isLoading || undefined}
        {...(rest as AnchorHTMLAttributes<HTMLAnchorElement>)}
      >
        {content}
      </a>
    );
  }

  return (
    <button
      ref={ref as React.Ref<HTMLButtonElement>}
      type={htmlType}
      className={classes}
      style={style}
      disabled={disabled || isLoading}
      aria-busy={isLoading || undefined}
      onClick={onClick}
      {...rest}
    >
      {content}
    </button>
  );
});

/* A real forwardRef: `TooltipTrigger`/`Dropdown` clone their child and attach a
   ref to anchor the popup, and a plain function component would drop it. */
export const Button = forwardRef<
  HTMLButtonElement | HTMLAnchorElement,
  ButtonProps
>(function Button(props, ref) {
  return <ButtonBase {...props} ref={ref} />;
});

export default Button;
