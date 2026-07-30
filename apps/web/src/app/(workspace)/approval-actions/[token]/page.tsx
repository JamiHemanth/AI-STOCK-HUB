"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Icon } from "@/components/icon";
import { api, ApiError } from "@/lib/api";
import type { ProductPage } from "@/lib/types";

type ApprovalAction = {
  request_id: string;
  branch_id: string;
  branch_code: string;
  branch_name: string;
  requester_name: string;
  product_id: string | null;
  product_name: string;
  sku: string | null;
  quantity: string;
  approved_quantity: string | null;
  priority: string;
  reason: string;
  request_status: string;
  admin_note: string | null;
  requested_at: string;
  token_status: "available" | "expired" | "used" | "revoked" | "request_closed";
  expires_at: string;
  action_available: boolean;
};

export default function ApprovalActionPage() {
  const params = useParams<{ token: string }>();
  const token = params.token;
  const path = `/notifications/approval-actions/${encodeURIComponent(token)}`;
  const client = useQueryClient();
  const [selectedProductId, setSelectedProductId] = useState<string | null>(null);
  const [approvedQuantity, setApprovedQuantity] = useState<string | null>(null);
  const [adminNote, setAdminNote] = useState<string | null>(null);
  const [decisionError, setDecisionError] = useState("");

  const action = useQuery({
    queryKey: ["approval-action", token],
    queryFn: () => api<ApprovalAction>(path),
    retry: false,
  });
  const products = useQuery({
    queryKey: ["products", "approval-action", action.data?.branch_id],
    queryFn: () => api<ProductPage>("/products?limit=100"),
    enabled: Boolean(action.data?.action_available && !action.data.product_id),
  });
  const decision = useMutation({
    mutationFn: (payload: {
      status: "approved" | "rejected";
      product_id: string | null;
      approved_quantity: string | null;
      admin_note: string | null;
    }) =>
      api<ApprovalAction>(path, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: async (result) => {
      client.setQueryData(["approval-action", token], result);
      await Promise.all([
        client.invalidateQueries({ queryKey: ["inventory"] }),
        client.invalidateQueries({ queryKey: ["product-requests"] }),
      ]);
    },
  });

  async function submitDecision(status: "approved" | "rejected") {
    const request = action.data;
    if (!request) return;
    const productId = selectedProductId ?? request.product_id ?? "";
    const quantity = approvedQuantity ?? request.approved_quantity ?? request.quantity;
    const note = adminNote ?? request.admin_note ?? "";
    setDecisionError("");
    try {
      await decision.mutateAsync({
        status,
        product_id: status === "approved" ? productId || null : null,
        approved_quantity: status === "approved" ? quantity || null : null,
        admin_note: note.trim() || null,
      });
    } catch (reason) {
      setDecisionError(
        reason instanceof ApiError ? reason.message : "The decision could not be saved.",
      );
    }
  }

  if (action.isPending) {
    return (
      <section className="mx-auto max-w-3xl py-12">
        <div className="surface rounded-[1.8rem] p-8">
          <div className="skeleton h-4 w-36" />
          <div className="skeleton mt-5 h-10 w-2/3" />
          <div className="skeleton mt-8 h-56 w-full" />
        </div>
      </section>
    );
  }

  if (action.error || !action.data) {
    const message =
      action.error instanceof ApiError
        ? action.error.message
        : "This secure approval request could not be opened.";
    return (
      <section className="mx-auto max-w-xl py-12">
        <article className="surface rounded-[1.8rem] p-8 text-center">
          <Icon name="shield" size={30} className="mx-auto text-[var(--danger)]" />
          <h1 className="mt-5 text-2xl font-black">Approval link unavailable</h1>
          <p className="muted mt-3 text-sm leading-6">{message}</p>
          <Link className="button-primary mt-7 inline-flex" href="/inventory">
            Open inventory
          </Link>
        </article>
      </section>
    );
  }

  const request = action.data;
  const productId = selectedProductId ?? request.product_id ?? "";
  const quantity = approvedQuantity ?? request.approved_quantity ?? request.quantity;
  const note = adminNote ?? request.admin_note ?? "";
  const requiresProduct = !request.product_id;
  const canApprove =
    request.action_available &&
    Boolean(productId) &&
    Number(quantity) > 0 &&
    Number(quantity) <= Number(request.quantity);

  return (
    <section className="mx-auto max-w-4xl py-8 sm:py-12">
      <motion.header
        className="page-header"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div>
          <p className="eyebrow">Secure approval</p>
          <h1 className="display-title mt-4 text-4xl sm:text-6xl">Branch stock request.</h1>
          <p className="muted mt-3 max-w-2xl text-sm leading-6">
            Review the branch details below. Stock changes only after you explicitly confirm
            approval.
          </p>
        </div>
        <span className="chip">
          <Icon name="shield" size={14} className="text-[var(--success)]" />
          {request.token_status.replace("_", " ")}
        </span>
      </motion.header>

      <div className="mt-7 grid gap-6 lg:grid-cols-[1.1fr_.9fr]">
        <article className="surface rounded-[1.8rem] p-6 sm:p-8">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="muted text-[10px] font-black uppercase tracking-[.18em]">
                {request.branch_name} · {request.branch_code}
              </p>
              <h2 className="mt-3 text-2xl font-black">{request.product_name}</h2>
              <p className="muted mt-1 text-xs">{request.sku ?? "New catalog requirement"}</p>
            </div>
            <span className="rounded-full bg-[var(--brand)]/10 px-3 py-1.5 text-[10px] font-black uppercase text-[var(--brand-bright)]">
              {request.priority}
            </span>
          </div>

          <div className="mt-7 grid grid-cols-2 gap-3">
            <div className="rounded-2xl bg-white/[.035] p-4">
              <p className="muted text-[10px]">Requested quantity</p>
              <p className="mt-2 text-xl font-black">
                {Number(request.quantity).toLocaleString("en-IN")}
              </p>
            </div>
            <div className="rounded-2xl bg-white/[.035] p-4">
              <p className="muted text-[10px]">Requested by</p>
              <p className="mt-2 truncate text-sm font-black">{request.requester_name}</p>
            </div>
          </div>

          <div className="mt-4 rounded-2xl border border-[var(--line)] p-4">
            <p className="muted text-[10px] font-black uppercase tracking-[.15em]">Reason</p>
            <p className="mt-2 text-sm leading-6">{request.reason}</p>
          </div>

          {!request.action_available && (
            <div className="mt-5 rounded-2xl border border-[var(--line)] bg-white/[.025] p-4 text-sm">
              This request can no longer be changed from this link. Current request status:{" "}
              <strong>{request.request_status}</strong>.
            </div>
          )}
        </article>

        <form
          className="surface-raised rounded-[1.8rem] p-6 sm:p-8"
          onSubmit={(event) => {
            event.preventDefault();
            void submitDecision("approved");
          }}
        >
          <p className="eyebrow">Administrator decision</p>
          <h2 className="mt-3 text-xl font-black">Confirm the final quantity.</h2>

          {requiresProduct && (
            <label className="mt-6 block text-[11px] font-extrabold">
              Catalog product
              <select
                className="field mt-2"
                value={productId}
                onChange={(event) => setSelectedProductId(event.target.value)}
                disabled={!request.action_available || products.isPending}
                required
              >
                <option value="">Select the product to receive</option>
                {(products.data?.items ?? []).map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name} · {product.sku}
                  </option>
                ))}
              </select>
            </label>
          )}

          <label className="mt-5 block text-[11px] font-extrabold">
            Approved quantity
            <input
              className="field mt-2"
              type="number"
              min="0.000001"
              max={request.quantity}
              step="0.000001"
              value={quantity}
              onChange={(event) => setApprovedQuantity(event.target.value)}
              disabled={!request.action_available}
              required
            />
          </label>

          <label className="mt-5 block text-[11px] font-extrabold">
            Administrator note
            <textarea
              className="field mt-2 min-h-24"
              maxLength={500}
              value={note}
              onChange={(event) => setAdminNote(event.target.value)}
              disabled={!request.action_available}
              placeholder="Optional decision note"
            />
          </label>

          {decisionError && (
            <p
              role="alert"
              className="mt-4 rounded-xl border border-[var(--danger)]/20 bg-[var(--danger)]/10 p-3 text-xs text-[var(--danger)]"
            >
              {decisionError}
            </p>
          )}

          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            <button
              className="button-primary"
              disabled={!canApprove || decision.isPending}
              type="submit"
            >
              <Icon name="check" size={15} />
              Approve
            </button>
            <button
              className="button-ghost"
              disabled={!request.action_available || decision.isPending}
              type="button"
              onClick={() => void submitDecision("rejected")}
            >
              Reject request
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
