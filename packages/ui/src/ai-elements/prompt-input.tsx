import * as React from "react";
import { ArrowUpIcon, Loader2Icon, SquareIcon } from "lucide-react";
import { Button } from "@octop/ui/components/button";
import { Textarea } from "@octop/ui/components/textarea";
import { cn } from "@octop/ui/lib/utils";

function PromptInput({
  className,
  children,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="ai-prompt-input"
      className={cn(
        "flex w-full flex-col overflow-hidden rounded-2xl border border-input bg-background shadow-xs transition-[border-color,box-shadow] focus-within:border-ring focus-within:ring-[3px] focus-within:ring-ring/20 dark:bg-card",
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}

function PromptInputHeader({
  className,
  children,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="ai-prompt-input-header"
      className={cn(
        "flex flex-wrap items-center gap-1.5 px-3 pt-2.5 pb-1",
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}

function PromptInputBody({
  className,
  children,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="ai-prompt-input-body"
      className={cn("flex min-w-0 flex-1 flex-col", className)}
      {...props}
    >
      {children}
    </div>
  );
}

const PromptInputTextarea = React.forwardRef<
  HTMLTextAreaElement,
  React.ComponentProps<typeof Textarea>
>(({ className, ...props }, ref) => (
  <Textarea
    ref={ref}
    data-slot="ai-prompt-input-textarea"
    className={cn(
      "min-h-11 w-full resize-none border-0 bg-transparent px-3.5 py-2.5 text-sm shadow-none focus-visible:border-transparent focus-visible:ring-0 dark:bg-transparent",
      className,
    )}
    {...props}
  />
));

PromptInputTextarea.displayName = "PromptInputTextarea";

function PromptInputFooter({
  className,
  children,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="ai-prompt-input-footer"
      className={cn(
        "flex items-center justify-between gap-2 px-3 pb-2.5 pt-1",
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}

function PromptInputTools({
  className,
  children,
  ...props
}: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="ai-prompt-input-tools"
      className={cn("flex min-w-0 items-center gap-1", className)}
      {...props}
    >
      {children}
    </div>
  );
}

function PromptInputButton({
  variant = "ghost",
  size = "sm",
  className,
  ...props
}: React.ComponentProps<typeof Button>) {
  return (
    <Button
      type="button"
      variant={variant}
      size={size}
      data-slot="ai-prompt-input-button"
      className={cn(
        "text-muted-foreground hover:bg-accent hover:text-foreground",
        className,
      )}
      {...props}
    />
  );
}

export type PromptInputStatus = "ready" | "submitted" | "streaming" | "error";

export interface PromptInputSubmitProps
  extends React.ComponentProps<typeof Button> {
  status?: PromptInputStatus;
}

function PromptInputSubmit({
  status = "ready",
  variant = "default",
  size = "icon",
  className,
  children,
  ...props
}: PromptInputSubmitProps) {
  let icon = <ArrowUpIcon className="size-4" />;
  if (status === "submitted") {
    icon = <Loader2Icon className="size-4 animate-spin" />;
  } else if (status === "streaming") {
    icon = <SquareIcon className="size-3.5 fill-current" />;
  }

  return (
    <Button
      type="button"
      variant={variant}
      size={size}
      data-slot="ai-prompt-input-submit"
      className={cn("size-8 rounded-full", className)}
      {...props}
    >
      {children ?? icon}
    </Button>
  );
}

export {
  PromptInput,
  PromptInputHeader,
  PromptInputBody,
  PromptInputTextarea,
  PromptInputFooter,
  PromptInputTools,
  PromptInputButton,
  PromptInputSubmit,
};
