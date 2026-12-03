import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const controlBase =
  "flex w-full items-center rounded-md border border-input bg-background text-foreground shadow-xs transition-[color,box-shadow,border-color] outline-none placeholder:text-muted-foreground/70 focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/25 disabled:cursor-not-allowed disabled:opacity-55";

export function toCssSize(size: number | string | undefined, fallback = 14) {
  if (size === undefined) return fallback;
  return typeof size === "number" ? size : Number.parseFloat(size) || fallback;
}
