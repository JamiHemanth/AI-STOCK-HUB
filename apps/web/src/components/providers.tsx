"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { I18nDocumentBridge } from "./i18n-document-bridge";

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 2_000,
            gcTime: 300_000,
            retry: 1,
            retryDelay: (attempt) => Math.min(1_000 * 2 ** attempt, 4_000),
            refetchOnWindowFocus: true,
            refetchOnReconnect: true,
          },
          mutations: { retry: 0 },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <I18nDocumentBridge />
      {children}
    </QueryClientProvider>
  );
}
