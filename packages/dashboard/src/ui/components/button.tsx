import {
  forwardRef,
  type AnchorHTMLAttributes,
  type ButtonHTMLAttributes,
  type CSSProperties,
  type MouseEvent,
  type ReactNode,
  type Ref,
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

const sizeClass: Record<ButtonSize, string> = {
  small: "h-7 gap-1 rounded-md px-2.5 text-[12px] [&_svg]:size-3.5",
  middle: "h-8 gap-1.5 rounded-md px-3 text-[13px] [&_svg]:size-4",
  large: "h-10 gap-2 rounded-lg px-4 text-sm [&_svg]:size-4",
};

const baseClass =
  "relative inline-flex select-none items-center justify-center whitespace-nowrap font-medium outline-none transition-[background-color,border-color,color,box-shadow,opacity] focus-visible:ring-[3px] focus-visible:ring-ring/25 active:translate-y-[0.5px] disabled:pointer-events-none disabled:opacity-50 cursor-pointer [&_svg]:shrink-0";

function variantClass(
  type: ButtonType,
  danger: boolean,
  ghost: boolean,
): string {
  if (danger) {
    switch (type) {
      case "primary":
        return "bg-destructive text-destructive-foreground shadow-xs hover:bg-destructive/90";
      case "text":
      case "ghost":
        return "text-destructive hover:bg-destructive/10";
      case "link":
        return "text-destructive underline-offset-4 hover:underline";
      case "dashed":
        return "border border-dashed border-destructive/45 bg-transparent text-destructive hover:bg-destructive/8";
      default:
        return "border border-destructive/45 bg-background text-destructive shadow-xs hover:bg-destructive/8";
    }
  }
  switch (type) {
    case "primary":
      return "bg-primary text-primary-foreground shadow-xs hover:bg-primary/88 active:bg-primary/80";
    case "text":
      return "bg-transparent text-foreground/80 hover:bg-accent hover:text-foreground";
    case "ghost":
      return ghost
        ? "border border-border bg-transparent text-foreground/80 hover:bg-accent hover:text-foreground"
        : "bg-transparent text-foreground/80 hover:bg-accent hover:text-foreground";
    case "link":
      return "bg-transparent text-primary underline-offset-4 hover:underline";
    case "dashed":
      return "border border-dashed border-input bg-transparent text-foreground/80 hover:border-ring/60 hover:text-foreground";
    case "default":
    default:
      return "border border-input bg-background text-foreground/85 shadow-xs hover:bg-accent hover:text-foreground";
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
  const classes = cn(
    baseClass,
    sizeClass[size] ?? sizeClass.middle,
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

export function Button(
  props: ButtonProps & { ref?: Ref<HTMLButtonElement | HTMLAnchorElement> },
) {
  return <ButtonBase {...props} ref={props.ref} />;
}

export default Button;
