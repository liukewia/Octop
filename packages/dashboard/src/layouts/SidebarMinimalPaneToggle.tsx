import { ArrowLeftRight, Sparkles } from "lucide-react";
import { Tooltip } from "@/ui";
import { useTranslation } from "react-i18next";
import { Button as UiButton } from "@octop/ui";
import { useLayoutMode } from "../context/LayoutModeContext";
import type { MinimalNavPane } from "./layoutModeStorage";
import styles from "./Sidebar.module.less";

export default function SidebarMinimalPaneToggle({
  settingsLabel,
  minimalPane,
  collapsed,
  onSelect,
}: {
  /** Name of the first navigation group. */
  settingsLabel: string;
  minimalPane: MinimalNavPane;
  /** Icon-only control when the rail is collapsed (desktop). */
  collapsed: boolean;
  onSelect: (pane: MinimalNavPane, opts?: { expand?: boolean }) => void;
}) {
  const { t } = useTranslation();
  const { setMinimalNewUiPreview } = useLayoutMode();
  const nextPane: MinimalNavPane =
    minimalPane === "records" ? "settings" : "records";
  const nextLabel =
    nextPane === "settings" ? settingsLabel : t("nav.paneRecords");

  if (collapsed) {
    return (
      <div className={styles.minimalPaneToggleCollapsed}>
        <Tooltip title={nextLabel} placement="right">
          <button
            type="button"
            className={styles.minimalPaneIconBtn}
            onClick={() => onSelect(nextPane, { expand: true })}
            aria-label={nextLabel}
          >
            <ArrowLeftRight size={16} strokeWidth={1.8} />
          </button>
        </Tooltip>
      </div>
    );
  }

  return (
    <div className={styles.minimalPaneHeader}>
      <span className={styles.navGroupLabel}>
        {minimalPane === "records" ? t("nav.paneRecords") : settingsLabel}
      </span>
      <div className="flex items-center gap-1">
        <Tooltip
          title={t(
            "account.minimalNewUiPreviewHint",
            "预览新版项目制工作区 UI",
          )}
          placement="top"
        >
          <UiButton
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setMinimalNewUiPreview(true)}
            className="h-6 gap-1 rounded-md px-2 text-[11px] font-medium shadow-none"
          >
            <Sparkles className="size-3" />
            {t("account.minimalNewUiPreviewShort", "新 UI")}
          </UiButton>
        </Tooltip>
        <Tooltip title={nextLabel} placement="top">
          <button
            type="button"
            className={styles.minimalPaneSwitchBtn}
            onClick={() => onSelect(nextPane)}
            aria-label={nextLabel}
          >
            <ArrowLeftRight size={14} strokeWidth={1.8} aria-hidden />
          </button>
        </Tooltip>
      </div>
    </div>
  );
}
