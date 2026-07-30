"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { useState } from "react";
import { Icon } from "@/components/icon";
import { api } from "@/lib/api";
import type { BranchSalesReport, CurrentUser } from "@/lib/types";

function initialPeriod() {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), 1);
  const format = (date: Date) =>
    `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(
      date.getDate(),
    ).padStart(2, "0")}`;
  return { start: format(start), end: format(now) };
}

function currency(value: number | string | null) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value ?? 0));
}

export default function ReportsPage() {
  const initial = initialPeriod();
  const [start, setStart] = useState(initial.start);
  const [end, setEnd] = useState(initial.end);
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  const report = useQuery({
    queryKey: ["reports", "branches", start, end],
    queryFn: () =>
      api<BranchSalesReport>(`/reports/branches?period_start=${start}&period_end=${end}`),
    enabled: Boolean(start && end && end >= start),
    staleTime: 0,
    refetchOnMount: "always",
  });
  const isAdmin = me.data?.permissions.includes("branches.all") ?? false;

  if (me.data && !isAdmin) {
    return (
      <div>
        <header className="page-header">
          <div>
            <p className="eyebrow">Branch reporting</p>
            <h1 className="display-title mt-4 text-5xl">Sales and requirements.</h1>
            <p className="muted mt-3 text-sm">
              Revenue and unit tracking use final customer prices. Margin, cost, and profit remain
              administrator-only.
            </p>
          </div>
          <Link className="button-primary" href="/inventory">
            Product requirements
          </Link>
        </header>
        <section className="mt-5 flex flex-wrap gap-3 rounded-3xl border border-[var(--line)] bg-white/[.02] p-4">
          <label className="text-[10px] font-bold">
            From
            <input className="field mt-2" type="date" value={start} onChange={(event) => setStart(event.target.value)} />
          </label>
          <label className="text-[10px] font-bold">
            To
            <input className="field mt-2" type="date" min={start} value={end} onChange={(event) => setEnd(event.target.value)} />
          </label>
        </section>
        <section className="surface mt-5 overflow-hidden rounded-[1.8rem]">
          <div className="panel-header">
            <div>
              <p className="text-base font-black">Assigned branch performance</p>
              <p className="muted mt-1 text-xs">{start} to {end}</p>
            </div>
          </div>
          <div className="divide-y divide-[var(--line)]">
            {report.data?.branches.map((branch) => (
              <Link
                className="grid gap-3 p-5 hover:bg-white/[.025] sm:grid-cols-[1fr_auto]"
                href={`/branches/${branch.branch_id}`}
                key={branch.branch_id}
              >
                <div>
                  <p className="text-sm font-black">{branch.branch_name}</p>
                  <p className="muted mt-1 text-[10px]">
                    {branch.completed_sales} sales · {Number(branch.units).toLocaleString("en-IN")} units
                  </p>
                </div>
                <p className="text-sm font-black">{currency(branch.revenue)}</p>
              </Link>
            ))}
          </div>
        </section>
      </div>
    );
  }

  function exportCsv() {
    if (!report.data) return;
    const rows = [
      ["StockHub detailed company sales report"],
      ["Reporting period", `${start} to ${end}`],
      ["Generated at", new Date().toLocaleString("en-IN")],
      [],
      [
        "Branch code",
        "Branch",
        "Revenue",
        "GST",
        "Cost of goods",
        "Gross profit",
        "Gross margin",
        "Completed sales",
        "Draft sales",
        "Units",
        "Average sale",
      ],
      ...report.data.branches.map((branch) => [
        branch.branch_code,
        branch.branch_name,
        branch.revenue,
        branch.tax,
        branch.cost_of_goods,
        branch.gross_profit,
        branch.gross_margin,
        String(branch.completed_sales),
        String(branch.draft_sales),
        branch.units,
        branch.average_sale,
      ]),
      [],
      [
        "TOTAL",
        "All authorized branches",
        report.data.total_revenue,
        report.data.total_tax,
        report.data.total_cost_of_goods,
        report.data.total_gross_profit,
        report.data.gross_margin,
        String(report.data.total_completed_sales),
        String(report.data.total_draft_sales),
        report.data.total_units,
        "",
      ],
    ];
    const csv = rows
      .map((row) =>
        row.map((value) => `"${String(value).replaceAll('"', '""')}"`).join(","),
      )
      .join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `stockhub-branch-sales-${start}-${end}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="print-report">
      <header className="page-header">
        <div>
          <p className="eyebrow">Executive reporting</p>
          <h1 className="display-title mt-4 text-5xl sm:text-6xl">Every branch. One truth.</h1>
          <p className="muted mt-4 text-sm">
            Auditable sales, tax, billing volume, and unit performance for administrators.
          </p>
        </div>
        <div className="page-header-actions no-print">
          <button className="button-secondary" onClick={exportCsv} disabled={!report.data}>
            Export CSV
          </button>
          <button className="button-primary" onClick={() => window.print()}>
            <Icon name="report" /> Print / Save PDF
          </button>
        </div>
      </header>

      <section className="no-print mt-7 flex flex-wrap gap-3 rounded-3xl border border-[var(--line)] bg-white/[.02] p-4">
        <label className="text-[10px] font-bold">
          From
          <input className="field mt-2" type="date" value={start} onChange={(event) => setStart(event.target.value)} />
        </label>
        <label className="text-[10px] font-bold">
          To
          <input className="field mt-2" type="date" min={start} value={end} onChange={(event) => setEnd(event.target.value)} />
        </label>
        <span className="chip self-end">
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              report.isFetching ? "animate-pulse bg-[var(--accent)]" : "bg-[var(--success)]"
            }`}
          />
          {report.isFetching ? "Updating report…" : "Values updated"}
        </span>
      </section>

      <section className="metric-grid metric-grid-4 mt-5" key={`metrics-${start}-${end}`}>
        {[
          ["Company revenue", currency(report.data?.total_revenue ?? 0), "Completed sales value"],
          ["Completed sales", String(report.data?.total_completed_sales ?? 0), "Paid branch orders"],
          ["Gross profit", currency(report.data?.total_gross_profit ?? 0), `${report.data?.gross_margin ?? 0}% margin`],
          ["Cost of goods", currency(report.data?.total_cost_of_goods ?? 0), "Captured at sale time"],
        ].map(([label, value, detail], index) => (
          <motion.article className="surface rounded-3xl p-5" key={label} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.05 }}>
            <p className="muted text-[10px] font-black uppercase tracking-[0.16em]">{label}</p>
            <p className="mt-3 text-3xl font-black tracking-[-0.05em]">{value}</p>
            <p className="muted mt-2 text-[10px]">{detail}</p>
          </motion.article>
        ))}
      </section>

      <section className="surface mt-5 rounded-[1.8rem] p-6" key={`summary-${start}-${end}`}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="eyebrow">Report interpretation</p>
            <h2 className="display-title mt-3 text-3xl">Detailed management summary.</h2>
          </div>
          <span className="chip">Generated {new Date().toLocaleDateString("en-IN")}</span>
        </div>
        <div className="mt-6 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {[
            {
              label: "Strongest branch",
              value:
                [...(report.data?.branches ?? [])].sort(
                  (a, b) => Number(b.revenue) - Number(a.revenue),
                )[0]?.branch_name ?? "No completed sales",
              detail: "Ranked by verified revenue",
            },
            {
              label: "Most profitable branch",
              value:
                [...(report.data?.branches ?? [])].sort(
                  (a, b) => Number(b.gross_profit) - Number(a.gross_profit),
                )[0]?.branch_name ?? "No completed sales",
              detail: `Company profit ${currency(report.data?.total_gross_profit ?? 0)}`,
            },
            {
              label: "Units moved",
              value: Number(report.data?.total_units ?? 0).toLocaleString("en-IN"),
              detail: "Across all completed bills",
            },
            {
              label: "Draft activity",
              value: String(report.data?.total_draft_sales ?? 0),
              detail: "Excluded from revenue and profit",
            },
          ].map((item) => (
            <div className="rounded-2xl border border-[var(--line)] bg-white/[.025] p-4" key={item.label}>
              <p className="muted text-[9px] font-black uppercase tracking-[.14em]">{item.label}</p>
              <p className="mt-2 truncate text-lg font-black">{item.value}</p>
              <p className="muted mt-2 text-[9px]">{item.detail}</p>
            </div>
          ))}
        </div>
        <p className="muted mt-5 text-xs leading-6">
          This management summary prioritizes completed-sale revenue, captured cost of goods,
          gross profit, margin, units, average bill value, and excluded draft volume. Open any branch row for
          product-level profit, employee contribution, inventory valuation, and daily sales detail.
        </p>
      </section>

      <section className="surface mt-5 overflow-hidden rounded-[1.8rem]">
        <div className="panel-header">
          <div>
            <p className="text-base font-black">Branch sales report</p>
            <p className="muted mt-1 text-xs">{start} to {end}</p>
          </div>
          <span className="chip">{report.data?.branches.length ?? 0} active branches</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1050px] text-left text-xs">
            <thead className="border-b border-[var(--line)] text-[10px] uppercase tracking-wider text-[var(--ink-muted)]">
              <tr>
                <th className="px-6 py-4">Branch</th>
                <th className="px-4 py-4">Revenue</th>
                <th className="px-4 py-4">GST</th>
                <th className="px-4 py-4">Cost</th>
                <th className="px-4 py-4">Profit</th>
                <th className="px-4 py-4">Margin</th>
                <th className="px-4 py-4">Sales</th>
                <th className="px-4 py-4">Units</th>
                <th className="px-6 py-4 text-right">Average bill</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--line)]">
              {report.data?.branches.map((branch) => (
                <tr className="data-row" key={branch.branch_id}>
                  <td className="px-6 py-5">
                    <Link
                      href={`/branches/${branch.branch_id}`}
                      className="font-black transition-colors hover:text-[var(--brand-bright)]"
                    >
                      {branch.branch_name} →
                    </Link>
                    <p className="muted mt-1 font-mono text-[9px]">{branch.branch_code}</p>
                    <span className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-orange-300/20 bg-orange-300/[.07] px-2 py-1 text-[8px] font-black uppercase tracking-wider text-orange-200/75">
                      <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--success)]" />
                      Live data synced
                    </span>
                  </td>
                  <td className="px-4 py-5 font-black">{currency(branch.revenue)}</td>
                  <td className="px-4 py-5">{currency(branch.tax)}</td>
                  <td className="px-4 py-5">{currency(branch.cost_of_goods)}</td>
                  <td className="px-4 py-5 font-black text-[var(--success)]">{currency(branch.gross_profit)}</td>
                  <td className="px-4 py-5">{branch.gross_margin}%</td>
                  <td className="px-4 py-5">{branch.completed_sales}<span className="muted ml-1">completed</span></td>
                  <td className="px-4 py-5">{Number(branch.units).toLocaleString("en-IN")}</td>
                  <td className="px-6 py-5 text-right font-black">{currency(branch.average_sale)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
