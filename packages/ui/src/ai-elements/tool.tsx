import * as React from "react";
import {
  CheckCircleIcon,
  ChevronDownIcon,
  ClockIcon,
  WrenchIcon,
  XCircleIcon,
} from "lucide-react";
import { Badge } from "@octop/ui/components/badge";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@octop/ui/components/collapsible";
import { cn } from "@octop/ui/lib/utils";

export type ToolState =
  | "input-streaming"
  | "input-available"
  | "output-available"
  | "output-error";

function Tool({
  className,
  children,
  ...props
}: React.ComponentProps<typeof Collapsible>) {
  return (
    <Collapsible
      data-slot="ai-tool"
      className={cn(
        "group/tool w-full overflow-hidden rounded-lg border border-border bg-card text-card-foreground",
        className,
      )}
      {...props}
    >
      {children}
    </Collapsible>
  );
}

export interface ToolHeaderProps
  extends Omit<React.ComponentProps<typeof CollapsibleTrigger>, "title"> {
  title?: React.ReactNode;
  state?: ToolState;
  stateLabel?: string;
  icon?: React.ReactNode;
}

function ToolStateBadge({
  state,
  label,
}: {
  state: ToolState;
  label?: string;
}) {
  const defaultLabel =
    state === "output-available"
      ? "Completed"
      : state === "output-error"
        ? "Error"
        : state === "input-streaming"
          ? "Pending"
          : "Running";

  const icon =
    state === "output-available" ? (
      <CheckCircleIcon className="size-3 text-emerald-600 dark:text-emerald-400" />
    ) : state === "output-error" ? (
      <XCircleIcon className="size-3 text-destructive" />
    ) : (
      <ClockIcon className="size-3 animate-pulse text-amber-500" />
    );

  return (
    <Badge
      variant={state === "output-error" ? "destructive" : "secondary"}
      className="h-5 gap-1 rounded-full px-2 text-[11px] font-medium"
    >
      {icon}
      <span>{label ?? defaultLabel}</span>
    </Badge>
  );
}

function ToolHeader({
  title,
  state = "input-available",
  stateLabel,
  icon,
  className,
  children,
  ...props
}: ToolHeaderProps) {
  return (
    <CollapsibleTrigger
      data-slot="ai-tool-header"
      className={cn(
        "flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs font-medium text-foreground transition-colors hover:bg-muted/50 cursor-pointer border-0 bg-transparent",
        className,
      )}
      {...props}
    >
      {children ?? (
        <>
          <div className="flex min-w-0 items-center gap-2">
            {icon ?? <WrenchIcon className="size-3.5 shrink-0 text-muted-foreground" />}
            <span className="truncate font-medium">{title}</span>
            <ToolStateBadge state={state} label={stateLabel} />
          </div>
          <ChevronDownIcon className="size-3.5 shrink-0 text-muted-foreground transition-transform group-data-[open]/tool:rotate-180" />
        </>
      )}
    </CollapsibleTrigger>
  );
}

function ToolContent({
  className,
  children,
  ...props
}: React.ComponentProps<typeof CollapsibleContent>) {
  return (
    <CollapsibleContent
      data-slot="ai-tool-content"
      className={cn(
        "space-y-3 border-t border-border bg-background/60 p-3 text-xs",
        className,
      )}
      {...props}
    >
      {children}
    </CollapsibleContent>
  );
}

export interface ToolInputProps extends React.ComponentProps<"div"> {
  input: unknown;
  label?: string;
}

function ToolInput({
  input,
  label = "Parameters",
  className,
  ...props
}: ToolInputProps) {
  const formatted =
    typeof input === "string" ? input : JSON.stringify(input, null, 2);

  return (
    <div
      data-slot="ai-tool-input"
      className={cn("space-y-1.5 overflow-hidden", className)}
      {...props}
    >
      <div className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
        {label}
      </div>
      <pre className="max-h-60 overflow-auto rounded-md border border-border/70 bg-muted/50 p-2.5 font-mono text-[11px] leading-relaxed text-foreground">
        <code>{formatted}</code>
      </pre>
    </div>
  );
}

export interface ToolOutputProps extends React.ComponentProps<"div"> {
  output?: unknown;
  errorText?: string;
  label?: string;
}

function ToolOutput({
  output,
  errorText,
  label = "Result",
  className,
  children,
  ...props
}: ToolOutputProps) {
  const formatted =
    errorText ??
    (typeof output === "string"
      ? output
      : output !== undefined
        ? JSON.stringify(output, null, 2)
        : "");

  return (
    <div
      data-slot="ai-tool-output"
      className={cn("space-y-1.5 overflow-hidden", className)}
      {...props}
    >
      <div
        className={cn(
          "text-[11px] font-medium uppercase tracking-wider",
          errorText ? "text-destructive" : "text-muted-foreground",
        )}
      >
        {label}
      </div>
      {children ? (
        children
      ) : (
        <pre
          className={cn(
            "max-h-72 overflow-auto rounded-md border p-2.5 font-mono text-[11px] leading-relaxed",
            errorText
              ? "border-destructive/30 bg-destructive/8 text-destructive-foreground"
              : "border-border/70 bg-muted/50 text-foreground",
          )}
        >
          <code>{formatted}</code>
        </pre>
      )}
    </div>
  );
}

export { Tool, ToolHeader, ToolContent, ToolInput, ToolOutput, ToolStateBadge };
