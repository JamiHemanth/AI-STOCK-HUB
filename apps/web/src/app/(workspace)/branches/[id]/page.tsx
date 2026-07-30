"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { BusinessAssistant } from "@/components/business-assistant";
import { Icon } from "@/components/icon";
import { api } from "@/lib/api";
import type { BranchDetailReport, CurrentUser } from "@/lib/types";

type Tab = "products" | "employees" | "inventory";

function initialPeriod() {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), 1);
  const format = (value: Date) =>
    `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(
      value.getDate(),
    ).padStart(2, "0")}`;
  return { start: format(start), end: format(now) };
}

function currency(value: string | number | null) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value ?? 0));
}

function Metric({
  label,
  value,
  detail,
  icon,
}: {
  label: string;
  value: string;
  detail: string;
  icon: "sales" | "activity" | "target" | "inventory";
}) {
  return (
    <motion.article
      className="surface rounded-3xl p-5"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -3 }}
    >
      <Icon name={icon} className="text-[var(--brand-bright)]" />
      <p className="muted mt-5 text-[10px] font-black uppercase tracking-[0.16em]">{label}</p>
      <p className="mt-2 text-3xl font-black tracking-[-0.05em]">{value}</p>
      <p className="muted mt-2 text-[10px]">{detail}</p>
    </motion.article>
  );
}

export default function BranchIntelligencePage() {
  const params = useParams<{ id: string }>();
  const initial = initialPeriod();
  const [start, setStart] = useState(initial.start);
  const [end, setEnd] = useState(initial.end);
  const [tab, setTab] = useState<Tab>("products");
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  const isAdmin = me.data?.permissions.includes("branches.all") ?? false;
  const report = useQuery({
    queryKey: ["branch-detail", params.id, start, end],
    queryFn: () =>
      api<BranchDetailReport>(
        `/reports/branches/${params.id}?period_start=${start}&period_end=${end}`,
      ),
    enabled: Boolean(params.id && start && end && end >= start),
  });
  const data = report.data;
  const maxDailyRevenue = Math.max(
    ...(data?.daily_sales.map((item) => Number(item.revenue)) ?? [1]),
    1,
  );

  function exportProductCsv() {
    if (!data) return;
    const rows = [
      [
        "SKU",
        "Product",
        "Units",
        "Net sales",
        "GST",
        "Revenue",
        "Cost of goods",
        "Gross profit",
        "Gross margin",
        "Revenue share",
      ],
      ...data.products.map((product) => [
        product.sku,
        product.product_name,
        product.units,
        product.net_sales,
        product.tax,
        product.revenue,
        product.cost_of_goods,
        product.gross_profit,
        product.gross_margin,
        product.revenue_share,
      ]),
    ];
    const csv = rows
      .map((row) =>
        row.map((value) => `"${String(value ?? "").replaceAll('"', '""')}"`).join(","),
      )
      .join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${data.branch_code}-product-profit-${start}-${end}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  if (report.isPending) return <div className="skeleton h-[900px]" />;
  if (!data) {
    return (
      <div className="surface rounded-3xl p-10 text-center">
        <p className="text-xl font-black">Branch report unavailable</p>
        <p className="muted mt-2 text-sm">Check your branch authorization and report period.</p>
        <Link href="/reports" className="button-primary mt-6">Return to reports</Link>
      </div>
    );
  }

  if (!isAdmin) {
    return (
      <div>
        <header className="page-header">
          <div>
            <p className="eyebrow">Branch operations</p>
            <h1 className="display-title mt-4 text-5xl">{data.branch_name}</h1>
            <p className="muted mt-3 text-sm">
              Sales volume, product demand, and stock requirements. Cost, margin, and profit are
              administrator-only.
            </p>
          </div>
          <Link className="button-primary" href="/inventory">
            Track product requirements
          </Link>
        </header>
        <section className="metric-grid metric-grid-4">
          <Metric icon="sales" label="Sales revenue" value={currency(data.revenue)} detail="Final customer prices" />
          <Metric icon="activity" label="Completed sales" value={String(data.completed_sales)} detail="Verified customer bills" />
          <Metric icon="target" label="Units sold" value={Number(data.units).toLocaleString("en-IN")} detail={`${start} to ${end}`} />
          <Metric icon="inventory" label="Units on hand" value={Number(data.inventory_units).toLocaleString("en-IN")} detail="Current requirement position" />
        </section>
        <section className="content-grid xl:grid-cols-2">
          <article className="surface overflow-hidden rounded-[1.8rem]">
            <div className="panel-header">
              <div>
                <p className="text-base font-black">Product demand</p>
                <p className="muted mt-1 text-xs">Final-price sales only</p>
              </div>
            </div>
            <div className="divide-y divide-[var(--line)]">
              {data.products.map((product) => (
                <div className="flex items-center justify-between gap-4 p-5" key={product.product_id}>
                  <div>
                    <p className="text-sm font-black">{product.product_name}</p>
                    <p className="muted mt-1 text-[10px]">{product.sku} · {product.units} units</p>
                  </div>
                  <p className="text-sm font-black">{currency(product.revenue)}</p>
                </div>
              ))}
            </div>
          </article>
          <article className="surface overflow-hidden rounded-[1.8rem]">
            <div className="panel-header">
              <div>
                <p className="text-base font-black">Stock requirements</p>
                <p className="muted mt-1 text-xs">Quantity visibility without cost disclosure</p>
              </div>
            </div>
            <div className="divide-y divide-[var(--line)]">
              {data.inventory.map((item) => (
                <div className="flex items-center justify-between gap-4 p-5" key={item.product_id}>
                  <div>
                    <p className="text-sm font-black">{item.product_name}</p>
                    <p className="muted mt-1 text-[10px]">{item.locations} stock locations</p>
                  </div>
                  <div className="text-right text-xs">
                    <p className="font-black">{item.available} available</p>
                    <p className="muted mt-1">{item.on_hand} on hand</p>
                  </div>
                </div>
              ))}
            </div>
          </article>
        </section>
      </div>
    );
  }

  return (
    <div className="print-report">
      <header className="noise relative overflow-hidden rounded-[2rem] border border-white/10 bg-gradient-to-br from-[#70220f] via-[#36150e] to-[#120d0b] p-7 sm:p-9">
        <div className="absolute -right-20 -top-28 h-80 w-80 rounded-full bg-[var(--brand)]/25 blur-3xl" />
        <div className="page-header relative">
          <div>
            <Link href="/reports" className="no-print text-[10px] font-black uppercase tracking-wider text-orange-200/60">← All branch reports</Link>
            <p className="mt-5 text-[10px] font-black uppercase tracking-[0.2em] text-orange-200/60">{data.branch_code} · {data.timezone}</p>
            <h1 className="display-title mt-3 text-4xl sm:text-6xl">{data.branch_name}</h1>
            <p className="mt-4 max-w-xl text-sm text-orange-100/55">{data.address}</p>
          </div>
          <div className="page-header-actions no-print">
            <button className="button-secondary" onClick={exportProductCsv}>Export product profit CSV</button>
            <button className="button-primary" onClick={() => window.print()}><Icon name="report" /> Print / Save PDF</button>
          </div>
        </div>
      </header>

      <section className="no-print mt-5 flex flex-wrap gap-3 rounded-3xl border border-[var(--line)] bg-white/[.02] p-4">
        <label className="text-[10px] font-bold">From<input className="field mt-2" type="date" value={start} onChange={(event) => setStart(event.target.value)} /></label>
        <label className="text-[10px] font-bold">To<input className="field mt-2" type="date" min={start} value={end} onChange={(event) => setEnd(event.target.value)} /></label>
        <div className="ml-auto self-center text-right">
          <p className="muted text-[9px] uppercase tracking-wider">Accounting basis</p>
          <p className="mt-1 text-xs font-black">Sale-time cost snapshots · GST separated</p>
        </div>
      </section>

      <section className="metric-grid metric-grid-4 mt-5">
        <Metric icon="sales" label="Revenue incl. GST" value={currency(data.revenue)} detail={`${data.completed_sales} completed sales · avg ${currency(data.average_sale)}`} />
        <Metric icon="activity" label="Gross profit" value={currency(data.gross_profit)} detail={`${currency(data.net_sales)} net sales – ${currency(data.cost_of_goods)} COGS`} />
        <Metric icon="target" label="Gross margin" value={`${data.gross_margin}%`} detail={`${currency(data.tax)} GST kept separate`} />
        <Metric icon="inventory" label="Inventory value" value={currency(data.inventory_value)} detail={`${Number(data.inventory_units).toLocaleString("en-IN")} units on hand`} />
      </section>

      <section className="content-grid xl:grid-cols-[1.15fr_.85fr]">
        <article className="surface rounded-[1.8rem] p-6">
          <div className="flex items-end justify-between">
            <div><p className="text-base font-black">Daily sales and profit pulse</p><p className="muted mt-1 text-xs">Completed transactions in the selected period</p></div>
            <span className="chip">{data.units} units sold</span>
          </div>
          <div className="mt-8 flex h-56 items-end gap-2 overflow-x-auto border-b border-[var(--line)] pb-1">
            {data.daily_sales.map((day, index) => (
              <div className="group flex min-w-10 flex-1 flex-col items-center justify-end gap-2" key={day.day} title={`${day.day}: ${currency(day.revenue)} revenue, ${currency(day.profit)} profit`}>
                <motion.div
                  className="relative w-full min-w-7 rounded-t-lg bg-gradient-to-t from-[var(--brand-deep)] to-[var(--brand-bright)]"
                  initial={{ height: 0 }}
                  animate={{ height: `${Math.max((Number(day.revenue) / maxDailyRevenue) * 180, 8)}px` }}
                  transition={{ delay: index * 0.04, duration: 0.6 }}
                >
                  <span className="pointer-events-none absolute -top-9 left-1/2 hidden -translate-x-1/2 whitespace-nowrap rounded-lg bg-black px-2 py-1 text-[8px] group-hover:block">{currency(day.revenue)}</span>
                </motion.div>
                <span className="muted text-[8px]">{day.day.slice(8)}</span>
              </div>
            ))}
            {data.daily_sales.length === 0 && <p className="muted m-auto text-sm">No completed sales in this period.</p>}
          </div>
        </article>

        <article className="surface rounded-[1.8rem] p-6">
          <p className="text-base font-black">Branch intelligence signals</p>
          <p className="muted mt-1 text-xs">Automatically derived from operational data</p>
          <div className="mt-6 space-y-3">
            {data.products[0] && (
              <div className="rounded-2xl border border-[var(--line)] bg-white/[.02] p-4">
                <p className="text-[9px] font-black uppercase tracking-wider text-[var(--success)]">Top profit product</p>
                <p className="mt-2 text-sm font-black">{[...data.products].sort((a, b) => Number(b.gross_profit) - Number(a.gross_profit))[0].product_name}</p>
              </div>
            )}
            {data.employees[0] && (
              <div className="rounded-2xl border border-[var(--line)] bg-white/[.02] p-4">
                <p className="text-[9px] font-black uppercase tracking-wider text-[var(--brand-bright)]">Top employee contribution</p>
                <p className="mt-2 text-sm font-black">{data.employees[0].display_name} · {currency(data.employees[0].gross_profit)} profit</p>
              </div>
            )}
            {data.inventory.length > 0 && (
              <div className="rounded-2xl border border-[var(--line)] bg-white/[.02] p-4">
                <p className="text-[9px] font-black uppercase tracking-wider text-[var(--accent)]">Lowest available stock</p>
                <p className="mt-2 text-sm font-black">{[...data.inventory].sort((a, b) => Number(a.available) - Number(b.available))[0].product_name}</p>
              </div>
            )}
          </div>
        </article>
      </section>

      <section className="surface mt-5 overflow-hidden rounded-[1.8rem]">
        <div className="no-print flex gap-2 overflow-x-auto border-b border-[var(--line)] p-4">
          {([
            ["products", "Product profit & margin"],
            ["employees", "Employee contribution"],
            ["inventory", "Inventory position"],
          ] as [Tab, string][]).map(([value, label]) => (
            <button key={value} className={tab === value ? "button-primary" : "button-secondary"} onClick={() => setTab(value)}>{label}</button>
          ))}
        </div>

        {tab === "products" && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1050px] text-left text-xs">
              <thead className="border-b border-[var(--line)] text-[9px] uppercase tracking-wider text-[var(--ink-muted)]"><tr><th className="px-6 py-4">Product</th><th className="px-4 py-4">Units</th><th className="px-4 py-4">Net sales</th><th className="px-4 py-4">GST</th><th className="px-4 py-4">COGS</th><th className="px-4 py-4">Profit</th><th className="px-4 py-4">Margin</th><th className="px-6 py-4 text-right">Revenue share</th></tr></thead>
              <tbody className="divide-y divide-[var(--line)]">{data.products.map((product) => <tr className="data-row" key={product.product_id}><td className="px-6 py-5"><p className="font-black">{product.product_name}</p><p className="muted mt-1 font-mono text-[9px]">{product.sku}</p></td><td className="px-4 py-5">{product.units}</td><td className="px-4 py-5">{currency(product.net_sales)}</td><td className="px-4 py-5">{currency(product.tax)}</td><td className="px-4 py-5">{currency(product.cost_of_goods)}</td><td className="px-4 py-5 font-black text-[var(--success)]">{currency(product.gross_profit)}</td><td className="px-4 py-5">{product.gross_margin}%</td><td className="px-6 py-5 text-right">{product.revenue_share}%</td></tr>)}</tbody>
            </table>
          </div>
        )}

        {tab === "employees" && (
          <div className="grid gap-3 p-5 md:grid-cols-2 xl:grid-cols-3">
            {data.employees.map((employee) => (
              <article className="rounded-3xl border border-[var(--line)] bg-white/[.02] p-5" key={employee.user_id}>
                <div className="flex items-center justify-between"><span className="grid h-10 w-10 place-items-center rounded-xl bg-[var(--brand)]/10 font-black text-[var(--brand-bright)]">#{employee.rank}</span><span className="chip">{employee.target_attainment}% target</span></div>
                <p className="mt-5 text-base font-black">{employee.display_name}</p><p className="muted mt-1 text-[10px]">{employee.employee_number} · {employee.job_title}</p>
                <div className="mt-5 grid grid-cols-2 gap-3 text-xs"><div><p className="muted text-[9px]">Revenue</p><p className="mt-1 font-black">{currency(employee.revenue)}</p></div><div><p className="muted text-[9px]">Gross profit</p><p className="mt-1 font-black text-[var(--success)]">{currency(employee.gross_profit)}</p></div><div><p className="muted text-[9px]">Transactions</p><p className="mt-1 font-black">{employee.transactions}</p></div><div><p className="muted text-[9px]">Margin</p><p className="mt-1 font-black">{employee.gross_margin}%</p></div></div>
              </article>
            ))}
          </div>
        )}

        {tab === "inventory" && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left text-xs">
              <thead className="border-b border-[var(--line)] text-[9px] uppercase tracking-wider text-[var(--ink-muted)]"><tr><th className="px-6 py-4">Product</th><th className="px-4 py-4">On hand</th><th className="px-4 py-4">Available</th><th className="px-4 py-4">Average cost</th><th className="px-4 py-4">Locations</th><th className="px-6 py-4 text-right">Stock value</th></tr></thead>
              <tbody className="divide-y divide-[var(--line)]">{data.inventory.map((item) => <tr className="data-row" key={item.product_id}><td className="px-6 py-5"><p className="font-black">{item.product_name}</p><p className="muted mt-1 font-mono text-[9px]">{item.sku}</p></td><td className="px-4 py-5">{item.on_hand}</td><td className={`px-4 py-5 font-black ${Number(item.available) < 5 ? "text-[var(--danger)]" : "text-[var(--success)]"}`}>{item.available}</td><td className="px-4 py-5">{currency(item.average_cost)}</td><td className="px-4 py-5">{item.locations}</td><td className="px-6 py-5 text-right font-black">{currency(item.stock_value)}</td></tr>)}</tbody>
            </table>
          </div>
        )}
      </section>

      <section className="mt-5">
        <BusinessAssistant periodStart={start} periodEnd={end} branchId={data.branch_id} branchName={data.branch_name} />
      </section>
    </div>
  );
}
