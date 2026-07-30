"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { websocketUrl } from "@/lib/api";

export function LiveStatus({ compact = false }: { compact?: boolean }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<"connecting" | "live" | "offline">("connecting");

  useEffect(() => {
    let socket: WebSocket | undefined;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    let attempts = 0;

    const connect = () => {
      if (stopped) return;
      setState("connecting");
      socket = new WebSocket(websocketUrl());
      socket.onopen = () => {
        attempts = 0;
        setState("live");
      };
      socket.onmessage = (message) => {
        let event: { type?: string };
        try {
          event = JSON.parse(message.data) as { type?: string };
        } catch {
          return;
        }
        if (event.type === "inventory.stock.changed.v1") {
          void queryClient.invalidateQueries({ queryKey: ["inventory"] });
          void queryClient.invalidateQueries({ queryKey: ["reports"] });
          void queryClient.invalidateQueries({ queryKey: ["branch-detail"] });
        }
        if (
          event.type === "catalog.product.created.v1" ||
          event.type === "catalog.product.pricing.updated.v1"
        ) {
          void queryClient.invalidateQueries({ queryKey: ["products"] });
          void queryClient.invalidateQueries({ queryKey: ["inventory"] });
          void queryClient.invalidateQueries({ queryKey: ["reports"] });
          void queryClient.invalidateQueries({ queryKey: ["branch-detail"] });
        }
        if (event.type === "inventory.product.requested.v1") {
          void queryClient.invalidateQueries({ queryKey: ["product-requests"] });
        }
        if (
          event.type === "inventory.product_request.approved.v1" ||
          event.type === "inventory.product_request.rejected.v1"
        ) {
          void queryClient.invalidateQueries({ queryKey: ["product-requests"] });
          void queryClient.invalidateQueries({ queryKey: ["products"] });
          void queryClient.invalidateQueries({ queryKey: ["inventory"] });
          void queryClient.invalidateQueries({ queryKey: ["reports"] });
          void queryClient.invalidateQueries({ queryKey: ["branch-detail"] });
        }
        if (event.type === "sales.completed.v1") {
          void queryClient.invalidateQueries({ queryKey: ["inventory"] });
          void queryClient.invalidateQueries({ queryKey: ["performance"] });
          void queryClient.invalidateQueries({ queryKey: ["reports"] });
          void queryClient.invalidateQueries({ queryKey: ["branch-detail"] });
          void queryClient.invalidateQueries({ queryKey: ["invoices"] });
          void queryClient.invalidateQueries({ queryKey: ["payments"] });
        }
        if (event.type === "billing.credit_note.issued.v1") {
          void queryClient.invalidateQueries({ queryKey: ["inventory"] });
          void queryClient.invalidateQueries({ queryKey: ["invoices"] });
          void queryClient.invalidateQueries({ queryKey: ["payments"] });
          void queryClient.invalidateQueries({ queryKey: ["reports"] });
          void queryClient.invalidateQueries({ queryKey: ["branch-detail"] });
        }
      };
      socket.onclose = () => {
        setState("offline");
        if (!stopped) {
          retry = setTimeout(connect, Math.min(30_000, 1000 * 2 ** attempts++));
        }
      };
    };

    connect();
    return () => {
      stopped = true;
      if (retry) clearTimeout(retry);
      socket?.close();
    };
  }, [queryClient]);

  const color =
    state === "live"
      ? "bg-[var(--success)] text-[var(--success)]"
      : state === "connecting"
        ? "bg-[var(--accent)] text-[var(--accent)]"
        : "bg-[var(--danger)] text-[var(--danger)]";

  if (compact) {
    return (
      <span
        className={`h-2 w-2 rounded-full ${color} animate-pulse-ring lg:hidden`}
        title={`Realtime ${state}`}
      />
    );
  }

  return (
    <span className="chip uppercase tracking-[0.14em]">
      <i className={`h-1.5 w-1.5 rounded-full ${color} animate-pulse-ring`} />
      {state}
    </span>
  );
}
