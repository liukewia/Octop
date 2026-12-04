import { useTranslation } from "react-i18next";
import { Button, Loader, Shimmer } from "@octop/ui";
import { useElapsedSince } from "../../../hooks/useElapsedSeconds";
import styles from "../index.module.less";

interface ThinkingBubbleProps {
  onCancel?: () => void;
  startedAt: number;
}

export default function ThinkingBubble({
  onCancel,
  startedAt,
}: ThinkingBubbleProps) {
  const { t } = useTranslation();
  const typingSrc = `${import.meta.env.BASE_URL}octop-mascot-type.webp`;
  const elapsed = useElapsedSince(startedAt);

  return (
    <div className={styles.thinkingBubble} data-slot="ai-message" data-from="assistant">
      <div className={styles.avatarCol}>
        <div className={styles.botAvatar}>
          <img src={typingSrc} alt="" aria-hidden draggable={false} />
        </div>
      </div>
      <div className={styles.thinkingContent}>
        <Loader size={14} />
        <Shimmer className={styles.thinkingText}>
          {t("chat.thinking")}
          {` · ${elapsed}s`}
        </Shimmer>
        {onCancel && (
          <Button
            variant="ghost"
            size="sm"
            className={styles.thinkingCancelBtn}
            onClick={onCancel}
            type="button"
            title={t("common.cancel")}
          >
            {t("common.cancel")}
          </Button>
        )}
      </div>
    </div>
  );
}
