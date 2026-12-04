export const PDF_PREVIEW_CLASS =
  "flex flex-col flex-1 min-h-0 w-full h-full bg-muted focus:outline-none focus-visible:outline-2 focus-visible:outline-primary focus-visible:-outline-offset-2";

export const PDF_TOOLBAR_CLASS =
  "relative flex-none flex flex-wrap items-center justify-between gap-x-3 gap-y-2 py-1.5 px-3 border-b border-border bg-card";

export const PDF_SCROLL_CLASS =
  "flex-1 min-h-0 min-w-0 overflow-auto pt-3 px-4 pb-5 overscroll-contain";

/** Thin top progress bar: real percent while downloading, sliding
 * (indeterminate) while pdf.js parses. */
export function PdfLoadingBar({ percent }: { percent?: number | null }) {
  const clamped =
    percent != null && Number.isFinite(percent)
      ? Math.max(2, Math.min(100, Math.round(percent)))
      : null;

  return (
    <div
      data-slot="pdf-loading-bar"
      className="absolute left-0 right-0 -bottom-px h-0.5 overflow-hidden pointer-events-none"
      aria-hidden
    >
      <div
        className={
          clamped != null
            ? "h-full bg-[#4b74fa] transition-[width] duration-150 ease-out"
            : "octop-pdf-loading-bar-indeterminate"
        }
        style={clamped != null ? { width: clamped + "%" } : undefined}
      />
    </div>
  );
}

/** Clean paper placeholder (no fake text lines) shared by skeletons. */
function SkelPage() {
  return (
    <div
      data-slot="pdf-skeleton-page"
      className="octop-pdf-skel-paper w-full max-w-[640px] aspect-[1/1.4142] rounded shadow-[0_1px_4px_rgba(0,0,0,0.08)]"
      aria-hidden
    />
  );
}

/** Full viewer skeleton + real download percent, shown while the blob loads. */
export function PdfViewerSkeleton({ percent }: { percent?: number | null }) {
  return (
    <div className={PDF_PREVIEW_CLASS} aria-busy="true">
      <div className={PDF_TOOLBAR_CLASS}>
        <PdfLoadingBar percent={percent} />
      </div>
      <div className={PDF_SCROLL_CLASS}>
        <SkelPage />
        <SkelPage />
      </div>
    </div>
  );
}
