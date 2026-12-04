import * as React from "react";
import { BrainIcon, ChevronDownIcon } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@octop/ui/components/collapsible";
import { cn } from "@octop/ui/lib/utils";
import { Shimmer } from "./loader";

export interface ReasoningProps
  extends React.ComponentProps<typeof Collapsible> {
  isStreaming?: boolean;
}

function Reasoning({
  isStreaming = false,
  className,
  children,
  ...props
}: ReasoningProps) {
  return (
    <Collapsible
      data-slot="ai-reasoning"
      data-streaming={isStreaming ? "true" : "false"}
      className={cn("group/reasoning w-full", className)}
      {...props}
    >
      {children}
    </Collapsible>
  );
}

export interface ReasoningTriggerProps
  extends Omit<React.ComponentProps<typeof CollapsibleTrigger>, "title"> {
  isStreaming?: boolean;
  title?: React.ReactNode;
  duration?: number;
}

function ReasoningTrigger({
  isStreaming = false,
  title,
  duration,
  className,
  children,
  ...props
}: ReasoningTriggerProps) {
  return (
    <CollapsibleTrigger
      data-slot="ai-reasoning-trigger"
      className={cn(
        "flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs font-medium text-muted-foreground transition-colors hover:bg-accent/60 hover:text-foreground cursor-pointer border-0 bg-transparent",
        className,
      )}
      {...props}
    >
      {children ?? (
        <>
          <BrainIcon className="size-3.5 shrink-0" />
          {isStreaming ? (
            <Shimmer>{title ?? "Thinking..."}</Shimmer>
          ) : (
            <span>
              {title ??
                (duration !== undefined
                  ? `Thought for ${duration}s`
                  : "Reasoning")}
            </span>
          )}
          <ChevronDownIcon className="ml-auto size-3.5 shrink-0 transition-transform group-data-[open]/reasoning:rotate-180" />
        </>
      )}
    </CollapsibleTrigger>
  );
}

function ReasoningContent({
  className,
  children,
  ...props
}: React.ComponentProps<typeof CollapsibleContent>) {
  return (
    <CollapsibleContent
      data-slot="ai-reasoning-content"
      className={cn(
        "mt-1 rounded-lg border border-border/70 bg-muted/30 px-3 py-2 text-xs leading-relaxed text-muted-foreground",
        className,
      )}
      {...props}
    >
      {children}
    </CollapsibleContent>
  );
}

export { Reasoning, ReasoningTrigger, ReasoningContent };
