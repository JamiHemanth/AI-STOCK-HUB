"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { useState } from "react";
import { Icon } from "@/components/icon";
import { ThemedSelect } from "@/components/themed-select";
import { api } from "@/lib/api";
import type { Branch, CurrentUser, Invoice } from "@/lib/types";

function money(value: string | number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
}

export default function BillingPage() {
  const [branchId, setBranchId] = useState("");
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const invoices = useQuery({
    queryKey: ["invoices", branchId],
    queryFn: () =>
      api<Invoice[]>(
        `/billing/invoices${branchId ? `?branch_id=${branchId}` : ""}`,
      ),
    refetchInterval: 15_000,
  });
  const isEmployee =
    (me.data?.permissions.includes("performance.self") ?? false) &&
    !(me.data?.permissions.includes("performance.read") ?? false);
  const billed = invoices.data?.reduce((sum, invoice) => sum + Number(invoice.total), 0) ?? 0;
  const branchCount = new Set(invoices.data?.map((invoice) => invoice.branch_id)).size;
  const customerCount = new Set(
    invoices.data?.map((invoice) => invoice.customer?.name ?? "Walk-in customer"),
  ).size;

  return (
    <>
      <motion.header
        className="page-header"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <div>
          <p className="eyebrow">Sales billing</p>
          <h1 className="display-title mt-4 text-5xl sm:text-6xl">Customer bills.</h1>
          <p className="muted mt-4 max-w-2xl text-sm leading-6">
            Completed sales become clear branch-wise customer invoices, organized by city and
            selling location.
          </p>
        </div>
        {!isEmployee && (
          <label className="w-full text-[10px] font-black uppercase tracking-[.14em] text-[var(--ink-muted)] sm:w-auto">
            City / branch
            <ThemedSelect
              className="mt-2 min-w-64"
              value={branchId}
              onValueChange={setBranchId}
              ariaLabel="Billing city or branch"
              options={[
                { value: "", label: "All cities", description: "Every authorized branch" },
                ...(branches.data ?? []).map((branch) => ({
                  value: branch.id,
                  label: branch.name,
                  description: branch.code,
                })),
              ]}
            />
          </label>
        )}
      </motion.header>

      <section className="metric-grid metric-grid-3">
        {[
          ["Total billed", money(billed), `${invoices.data?.length ?? 0} completed sale bills`],
          ["Cities covered", String(branchCount), "Authorized billing locations"],
          ["Customers served", String(customerCount), "Named and walk-in customers"],
        ].map(([label, value, note], index) => (
          <motion.article
            className="surface rounded-[1.6rem] p-5"
            key={label}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.05 }}
          >
            <p className="muted text-[10px] font-black uppercase tracking-[.16em]">{label}</p>
            <p className="mt-3 text-2xl font-black">{value}</p>
            <p className="muted mt-2 text-[10px]">{note}</p>
          </motion.article>
        ))}
      </section>

      <section className="surface mt-5 overflow-hidden rounded-[1.8rem]">
        <div className="panel-header flex-wrap">
          <div>
            <p className="text-base font-black">
              {isEmployee ? "My customer bills" : "Branch and city bill register"}
            </p>
            <p className="muted mt-1 text-xs">
              {isEmployee
                ? "Only invoices created by your completed sales."
                : "Open any bill for products, customer details, and payment evidence."}
            </p>
          </div>
          <span className="chip">
            <Icon name="report" size={13} />
            Live invoice feed
          </span>
        </div>
        <div className="divide-y divide-[var(--line)]">
          {invoices.data?.map((invoice, index) => (
            <motion.div
              key={invoice.id}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: Math.min(index * 0.035, 0.3) }}
            >
              <Link
                href={`/billing/invoices/${invoice.id}`}
                className="grid gap-4 p-5 transition-colors hover:bg-white/[.025] sm:grid-cols-[1fr_auto] sm:items-center"
              >
                <span className="min-w-0">
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-black">{invoice.invoice_number}</span>
                    <span className="chip text-[8px]">{invoice.branch_name}</span>
                  </span>
                  <span className="mt-3 block truncate text-xl font-black tracking-[-.03em] text-[var(--ink)]">
                    {invoice.customer?.name ?? "Walk-in customer"}
                  </span>
                  <span className="muted mt-2 block text-[10px]">
                    Sale {invoice.sale_number} · Sold by {invoice.employee_name} ·{" "}
                    {new Date(invoice.issued_at).toLocaleString("en-IN")}
                  </span>
                </span>
                <span className="text-left sm:text-right">
                  <span className="block text-lg font-black">{money(invoice.total)}</span>
                  <span className="mt-1 block text-[9px] font-black uppercase tracking-wider text-[var(--success)]">
                    {invoice.status}
                  </span>
                </span>
              </Link>
            </motion.div>
          ))}
          {!invoices.isPending && !invoices.data?.length && (
            <div className="p-10 text-center">
              <Icon name="report" className="mx-auto text-[var(--ink-muted)]" />
              <p className="mt-3 text-sm font-black">No completed bills for this location</p>
              <p className="muted mt-1 text-xs">New sales appear here automatically.</p>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
