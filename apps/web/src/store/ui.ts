import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { AppLanguage } from "@/lib/i18n";

type UiState = {
  selectedBranchId?: string;
  setSelectedBranchId: (id: string) => void;
  language: AppLanguage;
  setLanguage: (language: AppLanguage) => void;
};

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      selectedBranchId: undefined,
      setSelectedBranchId: (selectedBranchId) => set({ selectedBranchId }),
      language: "en",
      setLanguage: (language) => set({ language }),
    }),
    {
      name: "stockhub-ui",
      partialize: (state) => ({ language: state.language }),
    },
  ),
);
