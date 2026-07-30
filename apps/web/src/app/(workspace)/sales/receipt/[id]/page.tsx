"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Icon } from "@/components/icon";
import { api } from "@/lib/api";
import type { Receipt } from "@/lib/types";

function currency(value: string) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
  }).format(Number(value));
}

export default function ReceiptPage() {
  const params = useParams<{ id: string }>();
  const receipt = useQuery({
    queryKey: ["receipt", params.id],
    queryFn: () => api<Receipt>(`/sales/${params.id}/receipt`),
  });
  if (receipt.isPending) return <div className="skeleton h-[720px]" />;
  if (!receipt.data) {
    return (
      <div className="surface rounded-3xl p-8 text-center">
        <p className="text-xl font-black">Receipt unavailable</p>
        <Link className="button-primary mt-5" href="/sales">Return to sales</Link>
      </div>
    );
  }
  const data = receipt.data;
  return (
    <div className="receipt-print mx-auto max-w-3xl">
      <div className="no-print mb-5 flex flex-wrap justify-between gap-3">
        <Link className="button-secondary" href="/sales">← Back to sales</Link>
        <button className="button-primary" onClick={() => window.print()}><Icon name="report" /> Print / Save PDF</button>
      </div>
      <motion.article className="surface-raised overflow-hidden rounded-[2rem]" initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }}>
        <div className="noise bg-gradient-to-br from-[#6f210e] to-[#1a0f0c] p-8 sm:p-10">
          <div className="flex flex-wrap justify-between gap-6">
            <div>
              <div className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-2xl bg-[var(--brand)] font-black">S</span><p className="text-xl font-black">StockHub AI</p></div>
              <p className="mt-6 text-3xl font-black">Sales receipt</p>
              <p className="mt-2 font-mono text-xs text-orange-100/60">{data.receipt_number}</p>
            </div>
            <div className="text-right text-xs">
              <p className="font-black">{data.branch_name}</p>
              <p className="mt-1 text-orange-100/55">{data.branch_address ?? data.branch_code}</p>
              <p className="mt-3 text-orange-100/55">{new Date(data.completed_at).toLocaleString("en-IN")}</p>
            </div>
          </div>
        </div>
        <div className="p-8 sm:p-10">
          <div className="grid gap-4 border-b border-[var(--line)] pb-6 text-xs sm:grid-cols-2">
            <div><p className="muted text-[9px] uppercase tracking-wider">Served by</p><p className="mt-2 font-black">{data.employee_name}</p><p className="muted mt-1">{data.employee_email}</p></div>
            <div className="sm:text-right"><p className="muted text-[9px] uppercase tracking-wider">Payment</p><p className="mt-2 font-black capitalize">{data.payment_status}</p><p className="muted mt-1">{data.payment_reference}</p></div>
          </div>
          <div className="mt-6 divide-y divide-[var(--line)]">
            {data.lines.map((line) => (
              <div className="grid grid-cols-[1fr_auto] gap-4 py-5" key={`${line.sku}-${line.product_name}`}>
                <div>
                  <p className="text-sm font-black">{line.product_name}</p>
                  <p className="muted mt-1 text-[10px]">{line.sku} · {Number(line.quantity)} × {currency(line.unit_price)} · GST {Number(line.tax_rate)}%</p>
                  <p className="mt-1 font-mono text-[8px] text-[var(--brand-bright)]">Product ID {line.product_id}</p>
                </div>
                <p className="text-sm font-black">{currency(line.line_total)}</p>
              </div>
            ))}
          </div>
          <div className="ml-auto mt-6 max-w-xs space-y-3 border-t border-[var(--line)] pt-6 text-xs">
            <div className="flex justify-between"><span className="muted">Subtotal</span><span>{currency(data.subtotal)}</span></div>
            <div className="flex justify-between"><span className="muted">GST</span><span>{currency(data.tax_total)}</span></div>
            <div className="flex justify-between pt-2 text-xl font-black"><span>Total</span><span>{currency(data.total)}</span></div>
          </div>
          <div className="mt-8 rounded-2xl border border-[var(--line)] bg-white/[.02] p-4 text-center">
            <p className="text-[10px] font-black uppercase tracking-[0.18em] text-[var(--success)]">Verified transaction</p>
            <p className="muted mt-2 break-all font-mono text-[8px]">{data.verification_id}</p>
          </div>
        </div>
      </motion.article>
    </div>
  );
}
