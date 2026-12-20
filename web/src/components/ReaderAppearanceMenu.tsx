import { useEffect, useId, useRef, useState } from "react";
import {
  MISSAL_LANGUAGE_OPTIONS,
  READER_FONT_SIZE_OPTIONS,
  type ReaderSettings,
} from "../lib/readerSettings";

export interface ReaderAppearanceMenuProps {
  settings: ReaderSettings;
  onChangeSettings: (next: ReaderSettings) => void;
}

export function ReaderAppearanceMenu({
  settings,
  onChangeSettings,
}: ReaderAppearanceMenuProps) {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const popoverId = useId();
  const sizeGroupLabelId = useId();
  const missalLanguageGroupLabelId = useId();

  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    };

    const handleOutsidePress = (event: MouseEvent | TouchEvent) => {
      const target = event.target;
      if (
        containerRef.current &&
        target instanceof Node &&
        !containerRef.current.contains(target)
      ) {
        setIsOpen(false);
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handleOutsidePress);
    document.addEventListener("touchstart", handleOutsidePress);

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handleOutsidePress);
      document.removeEventListener("touchstart", handleOutsidePress);
    };
  }, [isOpen]);

  return (
    <div className="reader-appearance" ref={containerRef}>
      <button
        type="button"
        className={`btn btn--sm reader-appearance__trigger ${
          isOpen ? "btn--primary" : "btn--quiet"
        }`}
        aria-expanded={isOpen}
        aria-haspopup="dialog"
        aria-controls={popoverId}
        aria-label="Aa Display Options"
        title="Display Options"
        onClick={() => setIsOpen((prev) => !prev)}
      >
        <span aria-hidden="true">Aa</span>
      </button>

      {isOpen && (
        <div
          id={popoverId}
          role="dialog"
          aria-label="Display Options"
          className="reader-appearance__popover"
        >
          <div className="reader-appearance__section">
            <span className="reader-appearance__label" id={sizeGroupLabelId}>
              Text Size
            </span>
            <div
              className="reader-appearance__sizes"
              role="group"
              aria-labelledby={sizeGroupLabelId}
            >
              {READER_FONT_SIZE_OPTIONS.map((option) => {
                const active = settings.fontSize === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    className={`reader-appearance__size-btn ${
                      active ? "reader-appearance__size-btn--active" : ""
                    }`}
                    aria-pressed={active}
                    aria-label={`Text size ${option.label}`}
                    onClick={() =>
                      onChangeSettings({ ...settings, fontSize: option.value })
                    }
                  >
                    {option.shortLabel}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="reader-appearance__section reader-appearance__section--divided">
            <span
              className="reader-appearance__label"
              id={missalLanguageGroupLabelId}
            >
              Missal Language
            </span>
            <div
              className="reader-appearance__segments"
              role="group"
              aria-labelledby={missalLanguageGroupLabelId}
            >
              {MISSAL_LANGUAGE_OPTIONS.map((option) => {
                const active = settings.missalLanguage === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    className={`reader-appearance__segment-btn ${
                      active ? "reader-appearance__segment-btn--active" : ""
                    }`}
                    aria-pressed={active}
                    aria-label={`Missal language ${option.shortLabel}`}
                    title={option.label}
                    onClick={() =>
                      onChangeSettings({
                        ...settings,
                        missalLanguage: option.value,
                      })
                    }
                  >
                    {option.shortLabel}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="reader-appearance__toggle">
            <span className="reader-appearance__toggle-text">
              <span className="reader-appearance__toggle-title">
                Verse &amp; paragraph numbers
              </span>
              <span className="reader-appearance__toggle-desc">
                Subtle inline superscripts for reference
              </span>
            </span>
            <input
              type="checkbox"
              className="reader-appearance__checkbox"
              checked={settings.showNumbers}
              onChange={(event) =>
                onChangeSettings({
                  ...settings,
                  showNumbers: event.target.checked,
                })
              }
            />
          </label>

          <label className="reader-appearance__toggle">
            <span className="reader-appearance__toggle-text">
              <span className="reader-appearance__toggle-title">
                End-of-chapter footnotes
              </span>
              <span className="reader-appearance__toggle-desc">
                Author notes (versification notes always show)
              </span>
            </span>
            <input
              type="checkbox"
              className="reader-appearance__checkbox"
              checked={settings.showFootnotes}
              onChange={(event) =>
                onChangeSettings({
                  ...settings,
                  showFootnotes: event.target.checked,
                })
              }
            />
          </label>
        </div>
      )}
    </div>
  );
}
