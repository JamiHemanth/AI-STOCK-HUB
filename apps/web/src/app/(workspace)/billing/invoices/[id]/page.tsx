"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { use } from "react";
import { api } from "@/lib/api";
import type { CurrentUser, Customer, Invoice } from "@/lib/types";
import { ThemedSelect } from "@/components/themed-select";

function money(value: string | number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
}

export default function InvoicePage({ params }: { params: Promise<{ id: string }> }) {
  const client = useQueryClient();
  const { id: invoiceId } = use(params);
  const invoice = useQuery({
    queryKey: ["invoice", invoiceId],
    queryFn: () => api<Invoice>(`/billing/invoices/${invoiceId}`),
    enabled: Boolean(invoiceId),
  });
  const customers = useQuery({
    queryKey: ["customers", invoice.data?.branch_id],
    queryFn: () =>
      api<Customer[]>(`/billing/customers?branch_id=${invoice.data?.branch_id}`),
    enabled: Boolean(invoice.data?.branch_id),
  });
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<CurrentUser>("/auth/me") });
  const canManage = me.data?.permissions.includes("sales.complete") ?? false;

  const assign = useMutation({
    mutationFn: (customerId: string) =>
      api<Invoice>(`/billing/invoices/${invoiceId}/customer`, {
        method: "PATCH",
        body: JSON.stringify({ customer_id: customerId || null }),
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["invoice", invoiceId] });
      void client.invalidateQueries({ queryKey: ["invoices"] });
    },
  });
  if (invoice.isPending) return <p className="muted">Loading secured invoice…</p>;
  if (!invoice.data) return <p className="text-[var(--danger)]">Invoice could not be loaded.</p>;
  const item = invoice.data;

  return (
    <>
      <header className="page-header">
        <div>
          <p className="eyebrow">GST tax invoice · FY {item.fiscal_year}</p>
          <h1 className="display-title mt-3 text-4xl sm:text-5xl">{item.invoice_number}</h1>
          <p className="muted mt-3 text-sm">{item.branch_name} · Sale {item.sale_number}</p>
        </div>
        <button className="button-primary print:hidden" onClick={() => window.print()}>Print invoice</button>
      </header>

      <section className="content-grid mt-7 lg:grid-cols-[1fr_320px]">
        <article className="surface rounded-[1.8rem] p-6 sm:p-8">
          <div className="grid gap-5 border-b border-[var(--line)] pb-6 sm:grid-cols-2">
            <div>
              <p className="muted text-[10px] uppercase">Issued by</p>
              <p className="mt-2 text-sm font-black">{item.branch_name}</p>
              <p className="muted mt-1 text-xs">{item.branch_address}</p>
            </div>
            <div>
              <p className="muted text-[10px] uppercase">Billed to</p>
              <p className="mt-2 text-2xl font-black tracking-[-.04em]">
                {item.customer?.name ?? "Walk-in customer"}
              </p>
              <p className="muted mt-1 text-xs">{item.customer?.gstin ? `GSTIN ${item.customer.gstin}` : "Retail invoice"}</p>
            </div>
          </div>
          <div className="mt-6 overflow-x-auto">
            <table className="w-full min-w-[650px] text-left text-xs">
              <thead className="muted border-b border-[var(--line)] text-[9px] uppercase">
                <tr><th className="pb-3">Product / Product ID</th><th>Qty</th><th>Rate</th><th>GST</th><th className="text-right">Total</th></tr>
              </thead>
              <tbody>
                {item.lines.map((line) => (
                  <tr className="border-b border-[var(--line)]" key={line.id}>
                    <td className="py-4">
                      <p className="font-black">{line.product_name}</p>
                      <p className="muted mt-1 text-[9px]">{line.sku}</p>
                      <p className="mt-1 font-mono text-[8px] text-[var(--brand-bright)]">ID {line.product_id}</p>
                    </td>
                    <td>{Number(line.quantity)}</td><td>{money(line.unit_price)}</td><td>{line.tax_rate}% · {money(line.tax_amount)}</td><td className="text-right font-black">{money(line.line_total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="ml-auto mt-6 max-w-xs space-y-2 text-sm">
            <div className="flex justify-between"><span className="muted">Subtotal</span><span>{money(item.subtotal)}</span></div>
            <div className="flex justify-between"><span className="muted">GST</span><span>{money(item.tax_total)}</span></div>
            <div className="flex justify-between border-t border-[var(--line)] pt-3 text-lg font-black"><span>Total</span><span>{money(item.total)}</span></div>
          </div>
        </article>

        <aside className="space-y-5 print:hidden">
          {canManage && (
            <article className="surface-raised rounded-[1.6rem] p-5">
              <p className="text-sm font-black">Customer assignment</p>
              <ThemedSelect
                className="mt-4"
                value={item.customer?.id ?? ""}
                onValueChange={(customerId) => assign.mutate(customerId)}
                ariaLabel="Invoice customer"
                options={[
                  { value: "", label: "Walk-in customer", description: "Retail invoice" },
                  ...(customers.data ?? []).map((customer) => ({
                    value: customer.id,
                    label: customer.name,
                    description: customer.gstin ? `GSTIN ${customer.gstin}` : customer.phone ?? "Customer",
                  })),
                ]}
              />
            </article>
          )}
          <article className="surface rounded-[1.6rem] p-5 text-xs">
            <p className="font-black">Audit details</p>
            <p className="muted mt-3">Issued {new Date(item.issued_at).toLocaleString("en-IN")}</p>
            <p className="muted mt-2">Processed by {item.employee_name}</p>
            <p className="muted mt-2">Payment {item.payment_reference}</p>
            <span className="chip mt-4">{item.status}</span>
          </article>
        </aside>
      </section>
    </>
  );
}
