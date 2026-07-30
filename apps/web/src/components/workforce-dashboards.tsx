"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type {
  Branch,
  CopilotAnswer,
  CurrentUser,
  InventorySummary,
  PerformanceMetric,
  PerformanceReport,
} from "@/lib/types";
import { Icon } from "./icon";
import { AnimatedGrowthChart } from "./animated-growth-chart";

function monthPeriod() {
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth(), 1);
  const end = new Date(today.getFullYear(), today.getMonth() + 1, 0);
  const iso = (value: Date) =>
    `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(
      value.getDate(),
    ).padStart(2, "0")}`;
  return { start: iso(start), end: iso(end) };
}

function currency(value: number | string) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value));
}

function Stat({
  label,
  value,
  detail,
  icon,
}: {
  label: string;
  value: string;
  detail: string;
  icon: "sales" | "target" | "package" | "activity";
}) {
  return (
    <motion.article
      className="surface rounded-3xl p-5"
      initial={{ opacity: 0, y: 14 }}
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

function GoalRing({ metric }: { metric: PerformanceMetric }) {
  const value = Math.max(0, Math.min(Number(metric.overall_attainment), 100));
  return (
    <div
      className="relative grid h-40 w-40 place-items-center rounded-full"
      style={{
        background: `conic-gradient(var(--brand) ${value * 3.6}deg, rgba(255,255,255,.07) 0)`,
      }}
    >
      <div className="grid h-[126px] w-[126px] place-items-center rounded-full bg-[var(--surface)] text-center">
        <div>
          <p className="text-3xl font-black">{Number(metric.overall_attainment).toFixed(0)}%</p>
          <p className="muted mt-1 text-[9px] font-bold uppercase tracking-wider">Target</p>
        </div>
      </div>
    </div>
  );
}

export function EmployeeDashboard({ user }: { user: CurrentUser }) {
  const period = monthPeriod();
  const branchId = user.branch_ids[0] ?? "";
  const report = useQuery({
    queryKey: ["performance", "me", period.start, period.end],
    queryFn: () =>
      api<PerformanceReport>(
        `/workforce/performance/me?period_start=${period.start}&period_end=${period.end}`,
      ),
  });
  const inventory = useQuery({
    queryKey: ["inventory", "summary", branchId],
    queryFn: () => api<InventorySummary>(`/inventory/summary?branch_id=${branchId}`),
    enabled: Boolean(branchId),
  });
  const metric = report.data?.employees[0];
  return (
    <>
      <section className="noise relative overflow-hidden rounded-[2rem] border border-white/10 bg-gradient-to-br from-[#70220f] via-[#35150e] to-[#130e0c] p-7 sm:p-9">
        <div className="absolute -right-16 -top-24 h-80 w-80 rounded-full bg-[var(--brand)]/30 blur-3xl" />
        <div className="relative grid items-center gap-8 lg:grid-cols-[1fr_auto]">
          <div>
            <p className="eyebrow text-orange-200">My performance</p>
            <h1 className="display-title mt-5 text-5xl sm:text-6xl">
              Make every sale
              <br />
              <span className="text-orange-200">move the target.</span>
            </h1>
            <p className="mt-5 max-w-xl text-sm leading-6 text-orange-50/60">
              Welcome, {user.display_name}. Record branch stock accurately, complete customer
              sales, and watch your verified results update here.
            </p>
          </div>
          {metric && <GoalRing metric={metric} />}
        </div>
      </section>

      <section className="metric-grid metric-grid-4 mt-5">
        <Stat
          icon="sales"
          label="My revenue"
          value={metric ? currency(metric.revenue) : "—"}
          detail={`Goal ${currency(metric?.revenue_target ?? 0)}`}
        />
        <Stat
          icon="activity"
          label="Completed sales"
          value={String(metric?.transactions ?? 0)}
          detail={`Goal ${metric?.transactions_target ?? 0} transactions`}
        />
        <Stat
          icon="package"
          label="Units sold"
          value={Number(metric?.units ?? 0).toLocaleString("en-IN")}
          detail={`Goal ${Number(metric?.units_target ?? 0).toLocaleString("en-IN")} units`}
        />
        <Stat
          icon="target"
          label="Branch rank"
          value={metric ? `#${metric.rank}` : "—"}
          detail={metric?.branch_name ?? "Assigned branch"}
        />
      </section>

      <section className="mt-5">
        <AnimatedGrowthChart
          title="My target growth"
          subtitle="Revenue, unit, and transaction attainment update from completed sales."
          points={[
            { label: "Revenue", value: Number(metric?.revenue_attainment ?? 0), detail: "of goal" },
            { label: "Units", value: Number(metric?.units_attainment ?? 0), detail: "of goal" },
            { label: "Sales", value: Number(metric?.transactions_attainment ?? 0), detail: "of goal" },
            { label: "Overall", value: Number(metric?.overall_attainment ?? 0), detail: "combined" },
          ]}
          valueFormatter={(value) => `${value.toFixed(0)}%`}
        />
      </section>

      <section className="surface mt-5 overflow-hidden rounded-[1.8rem]">
        <div className="panel-header">
          <div>
            <p className="text-base font-black">My branch stock position</p>
            <p className="muted mt-1 text-xs">
              Authorized live totals for {metric?.branch_name ?? "your assigned branch"}
            </p>
          </div>
          <Link className="button-secondary min-h-10 px-4 text-xs" href="/inventory">
            Open inventory <Icon name="arrow" size={13} />
          </Link>
        </div>
        <div className="grid gap-px bg-[var(--line)] sm:grid-cols-2 xl:grid-cols-4">
          {[
            {
              label: "Stocked products",
              value: inventory.isPending ? "—" : String(inventory.data?.stocked_products ?? 0),
              detail: "Available branch catalog",
            },
            {
              label: "Units on hand",
              value: inventory.isPending ? "—" : Number(inventory.data?.total_units ?? 0).toLocaleString("en-IN"),
              detail: "Physical branch stock",
            },
            {
              label: "Available to sell",
              value: inventory.isPending ? "—" : Number(inventory.data?.available_units ?? 0).toLocaleString("en-IN"),
              detail: "After reservations",
            },
            {
              label: "Low-stock lines",
              value: inventory.isPending ? "—" : String(inventory.data?.low_stock_lines ?? 0),
              detail: "10 or fewer available",
            },
          ].map((item, index) => (
            <motion.div
              className="bg-[var(--surface)] p-5"
              key={item.label}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.06 }}
            >
              <p className="muted text-[9px] font-black uppercase tracking-[.15em]">
                {item.label}
              </p>
              <p className="mt-2 text-2xl font-black tracking-[-.04em]">{item.value}</p>
              <p className="muted mt-2 text-[9px]">{item.detail}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section className="content-grid lg:grid-cols-2">
        <article className="surface rounded-[1.8rem] p-6">
          <p className="eyebrow">Daily workflow</p>
          <h2 className="display-title mt-4 text-3xl">Keep operations accurate.</h2>
          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            <Link href="/inventory" className="surface-raised rounded-2xl p-5 transition-transform hover:-translate-y-1">
              <Icon name="inventory" className="text-[var(--brand-bright)]" />
              <p className="mt-7 text-sm font-black">Update branch stock</p>
              <p className="muted mt-2 text-[10px] leading-4">Record receipts, adjustments, and transfers.</p>
            </Link>
            <Link href="/sales" className="surface-raised rounded-2xl p-5 transition-transform hover:-translate-y-1">
              <Icon name="sales" className="text-[var(--brand-bright)]" />
              <p className="mt-7 text-sm font-black">Create a customer sale</p>
              <p className="muted mt-2 text-[10px] leading-4">Complete billing and generate a receipt.</p>
            </Link>
          </div>
        </article>
        <article className="surface rounded-[1.8rem] p-6">
          <p className="text-sm font-black">Target breakdown</p>
          <p className="muted mt-1 text-xs">{period.start} to {period.end}</p>
          <div className="mt-6 space-y-5">
            {[
              ["Revenue", metric?.revenue_attainment ?? "0"],
              ["Units", metric?.units_attainment ?? "0"],
              ["Transactions", metric?.transactions_attainment ?? "0"],
            ].map(([label, amount]) => (
              <div key={label}>
                <div className="mb-2 flex justify-between text-xs">
                  <span className="muted">{label}</span>
                  <span className="font-black">{Number(amount).toFixed(0)}%</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-white/[.06]">
                  <motion.div
                    className="h-full rounded-full bg-gradient-to-r from-[var(--brand)] to-[var(--accent)]"
                    initial={{ width: 0 }}
                    animate={{ width: `${Math.min(Number(amount), 100)}%` }}
                    transition={{ duration: 0.8 }}
                  />
                </div>
              </div>
            ))}
          </div>
        </article>
      </section>
    </>
  );
}

export function ManagerDashboard({ user }: { user: CurrentUser }) {
  const period = monthPeriod();
  const [question, setQuestion] = useState("Who is my best employee this month?");
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const report = useQuery({
    queryKey: ["performance", "team", period.start, period.end],
    queryFn: () =>
      api<PerformanceReport>(
        `/workforce/performance?period_start=${period.start}&period_end=${period.end}`,
      ),
  });
  const copilot = useMutation({
    mutationFn: (prompt: string) =>
      api<CopilotAnswer>("/workforce/copilot", {
        method: "POST",
        body: JSON.stringify({
          question: prompt,
          period_start: period.start,
          period_end: period.end,
        }),
      }),
  });
  async function ask(event: FormEvent) {
    event.preventDefault();
    await copilot.mutateAsync(question);
  }
  const top = report.data?.employees[0];
  return (
    <>
      <header className="page-header">
        <div>
          <p className="eyebrow">Branch command</p>
          <h1 className="display-title mt-4 text-5xl">Lead with evidence.</h1>
          <p className="muted mt-3 text-sm">
            {user.display_name} · {branches.data?.map((branch) => branch.name).join(", ")}
          </p>
        </div>
        <Link className="button-primary" href="/team">
          <Icon name="team" /> Manage team
        </Link>
      </header>

      <section className="metric-grid metric-grid-4">
        <Stat icon="sales" label="Branch revenue" value={currency(report.data?.total_revenue ?? 0)} detail="Completed employee sales" />
        <Stat icon="activity" label="Transactions" value={String(report.data?.total_transactions ?? 0)} detail="Verified completed orders" />
        <Stat icon="package" label="Units sold" value={Number(report.data?.total_units ?? 0).toLocaleString("en-IN")} detail="Across your assigned branches" />
        <Stat icon="target" label="Top performer" value={top?.display_name.split(" ")[0] ?? "—"} detail={top ? `${top.overall_attainment}% target attainment` : "Waiting for sales"} />
      </section>

      <section className="content-grid xl:grid-cols-[1.05fr_.95fr]">
        <article className="surface overflow-hidden rounded-[1.8rem]">
          <div className="panel-header">
            <div>
              <p className="text-base font-black">Employee leaderboard</p>
              <p className="muted mt-1 text-xs">Ranked from completed sales and configured targets</p>
            </div>
          </div>
          <div className="divide-y divide-[var(--line)]">
            {report.data?.employees.map((employee) => (
              <div key={employee.user_id} className="ranked-row gap-4 p-5">
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-[var(--brand)]/10 text-sm font-black text-[var(--brand-bright)]">#{employee.rank}</span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-black">{employee.display_name}</p>
                  <p className="muted mt-1 text-[10px]">{employee.employee_number} · {employee.job_title}</p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-black">{currency(employee.revenue)}</p>
                  <p className="mt-1 text-[10px] text-[var(--success)]">{employee.overall_attainment}%</p>
                </div>
              </div>
            ))}
          </div>
        </article>

        <article className="noise relative overflow-hidden rounded-[1.8rem] border border-orange-400/20 bg-gradient-to-br from-[#5f1e0d] to-[#180f0c] p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-2xl bg-orange-100 text-[#371008]">
              <Icon name="spark" />
            </span>
            <div>
              <p className="text-sm font-black">Manager intelligence agent</p>
              <p className="text-[10px] text-orange-100/50">Answers only from authorized business data</p>
            </div>
          </div>
          <form className="mt-6" onSubmit={ask}>
            <textarea
              className="field min-h-28 resize-none"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              maxLength={500}
            />
            <button className="button-primary mt-3 w-full" disabled={copilot.isPending}>
              {copilot.isPending ? "Analyzing verified sales…" : "Ask StockHub agent"}
              <Icon name="arrow" />
            </button>
          </form>
          {copilot.data && (
            <motion.div className="mt-5 rounded-2xl border border-white/10 bg-black/20 p-5" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
              <p className="text-sm font-bold leading-6">{copilot.data.answer}</p>
              <div className="mt-4 flex flex-wrap gap-2">
                {copilot.data.evidence.map((item) => (
                  <span className="chip" key={item.label}>{item.label}: {item.value}</span>
                ))}
              </div>
              <p className="mt-4 text-[9px] text-orange-100/40">Evidence window: {copilot.data.period_start} to {copilot.data.period_end}</p>
            </motion.div>
          )}
          {copilot.error && (
            <p className="mt-4 text-xs text-[var(--danger)]">
              {copilot.error instanceof ApiError ? copilot.error.message : "The agent could not answer."}
            </p>
          )}
        </article>
      </section>
    </>
  );
}
