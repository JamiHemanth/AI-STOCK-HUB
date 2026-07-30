"use client";

import {
  languageOptions,
  type AppLanguage,
} from "@/lib/i18n";
import { useUiStore } from "@/store/ui";
import { ThemedSelect } from "./themed-select";

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const language = useUiStore((state) => state.language);
  const setLanguage = useUiStore((state) => state.setLanguage);

  return (
    <ThemedSelect
      ariaLabel="Application language"
      value={language}
      onValueChange={(value) => setLanguage(value as AppLanguage)}
      options={languageOptions.map((option) => ({
        value: option.code,
        label: option.nativeLabel,
      }))}
      className={compact ? "w-[7.5rem]" : "w-36"}
      buttonClassName={
        compact
          ? "min-h-9 rounded-xl px-3 py-2 text-[10px]"
          : "min-h-10 rounded-xl px-3 py-2 text-xs"
      }
    />
  );
}
