"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { languageOptions, translate, type AppLanguage } from "@/lib/i18n";
import { useUiStore } from "@/store/ui";
import { Icon } from "./icon";

export function LanguageSelector({ compact = false }: { compact?: boolean }) {
  const language = useUiStore((state) => state.language);
  const setLanguage = useUiStore((state) => state.setLanguage);
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const selected = languageOptions.find((option) => option.code === language) ?? languageOptions[0];

  useEffect(() => {
    function closeOnOutsidePress(event: PointerEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("pointerdown", closeOnOutsidePress);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePress);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, []);

  function choose(nextLanguage: AppLanguage) {
    setLanguage(nextLanguage);
    setOpen(false);
  }

  return (
    <div className="relative" ref={rootRef}>
      <button
        type="button"
        className={`group flex items-center justify-between gap-2 rounded-xl border border-orange-200/20 bg-[#211916] font-black text-[var(--ink)] shadow-[0_10px_30px_rgba(0,0,0,.22)] transition-all hover:-translate-y-0.5 hover:border-[var(--brand-bright)]/60 hover:bg-[#2a1e19] focus-visible:border-[var(--brand-bright)] ${
          compact ? "min-w-[4.6rem] px-2.5 py-2 text-[10px]" : "min-w-40 px-3.5 py-2.5 text-xs"
        }`}
        onClick={() => setOpen((value) => !value)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={translate(language, "language")}
      >
        <span className="flex min-w-0 items-center gap-2">
          <span className="grid h-6 w-6 shrink-0 place-items-center rounded-lg bg-[var(--brand)]/12 text-[10px] text-[var(--brand-bright)]">
            {selected.shortLabel}
          </span>
          {!compact && <span className="truncate">{selected.nativeLabel}</span>}
        </span>
        <Icon
          name="chevron"
          size={12}
          className={`text-[var(--brand-bright)] transition-transform duration-200 ${
            open ? "-rotate-90" : "rotate-90"
          }`}
        />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            className={`absolute z-[80] mt-2 overflow-hidden rounded-2xl border border-orange-200/20 bg-[#211916] p-1.5 shadow-[0_24px_70px_rgba(0,0,0,.55)] backdrop-blur-xl ${
              compact ? "right-0 w-52" : "right-0 w-60"
            }`}
            initial={{ opacity: 0, y: -8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.97 }}
            transition={{ duration: 0.18, ease: [0.16, 1, 0.3, 1] }}
            role="listbox"
            aria-label={translate(language, "language")}
          >
            <div className="border-b border-[var(--line)] px-3 py-2">
              <p className="text-[9px] font-black uppercase tracking-[.16em] text-[var(--brand-bright)]">
                {translate(language, "language")}
              </p>
            </div>
            {languageOptions.map((option, index) => {
              const active = option.code === language;
              return (
                <motion.button
                  type="button"
                  role="option"
                  aria-selected={active}
                  className={`mt-1 flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left transition-colors ${
                    active
                      ? "bg-[var(--brand)] text-white"
                      : "text-[var(--ink-soft)] hover:bg-white/[.06] hover:text-white"
                  }`}
                  key={option.code}
                  onClick={() => choose(option.code)}
                  initial={{ opacity: 0, x: 8 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.035 }}
                >
                  <span
                    className={`grid h-8 w-8 shrink-0 place-items-center rounded-xl text-xs font-black ${
                      active ? "bg-white/15" : "bg-[var(--brand)]/10 text-[var(--brand-bright)]"
                    }`}
                  >
                    {option.shortLabel}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-black">{option.nativeLabel}</span>
                    <span className={`mt-0.5 block text-[9px] ${active ? "text-white/65" : "muted"}`}>
                      {option.label}
                    </span>
                  </span>
                  {active && <Icon name="check" size={15} />}
                </motion.button>
              );
            })}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
