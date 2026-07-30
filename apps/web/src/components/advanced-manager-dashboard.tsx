"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { api } from "@/lib/api";
import type { Branch, BranchDetailReport, CurrentUser, PerformanceReport } from "@/lib/types";
import { Icon, type IconName } from "./icon";
import { AnimatedGrowthChart } from "./animated-growth-chart";
import { BranchSalesLineChart } from "./sales-intelligence-charts";
import { ManagerTeamAssistant } from "./manager-team-assistant";

function monthPeriod() {
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth(), 1);
  const end = new Date(today.getFullYear(), today.getMonth() + 1, 0);
  const format = (value: Date) =>
    `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(
      value.getDate(),
    ).padStart(2, "0")}`;
  return { start: format(start), end: format(end) };
}

function currency(value: string | number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value));
}

function Metric({
  icon,
  label,
  value,
  detail,
}: {
  icon: IconName;
  label: string;
  value: string;
  detail: string;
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

export function AdvancedManagerDashboard({ user }: { user: CurrentUser }) {
  const period = monthPeriod();
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const performance = useQuery({
    queryKey: ["performance", "team", period.start, period.end],
    queryFn: () =>
      api<PerformanceReport>(
        `/workforce/performance?period_start=${period.start}&period_end=${period.end}`,
      ),
  });
  const branch = branches.data?.[0];
  const branchDetail = useQuery({
    queryKey: ["reports", "branch", branch?.id, period.start, period.end],
    queryFn: () =>
      api<BranchDetailReport>(
        `/reports/branches/${branch?.id}?period_start=${period.start}&period_end=${period.end}`,
      ),
    enabled: Boolean(branch?.id),
    refetchInterval: 15_000,
  });
  const top = performance.data?.employees[0];

  return (
    <>
      <header className="page-header">
        <div>
          <p className="eyebrow">Branch command center</p>
          <h1 className="display-title mt-4 text-5xl sm:text-6xl">Know the whole branch.</h1>
          <p className="muted mt-4 text-sm">
            {user.display_name} · sales, people, final prices, product demand, and stock.
          </p>
        </div>
        <div className="page-header-actions">
          {branch && (
            <Link className="button-secondary" href={`/branches/${branch.id}`}>
              <Icon name="report" /> Detailed branch report
            </Link>
          )}
          <Link className="button-primary" href="/team">
            <Icon name="team" /> Manage employees
          </Link>
        </div>
      </header>

      <section className="metric-grid metric-grid-4">
        <Metric
          icon="sales"
          label="Branch revenue"
          value={currency(performance.data?.total_revenue ?? 0)}
          detail="Completed employee sales"
        />
        <Metric
          icon="activity"
          label="Transactions"
          value={String(performance.data?.total_transactions ?? 0)}
          detail="Verified paid orders"
        />
        <Metric
          icon="package"
          label="Units sold"
          value={Number(performance.data?.total_units ?? 0).toLocaleString("en-IN")}
          detail="Across the selected period"
        />
        <Metric
          icon="target"
          label="Top performer"
          value={top?.display_name.split(" ")[0] ?? "—"}
          detail={top ? `${top.overall_attainment}% combined target` : "Waiting for sales"}
        />
      </section>

      <section className="mt-5">
        <AnimatedGrowthChart
          title={`${branch?.name ?? "Branch"} sales growth`}
          subtitle="Employee revenue contribution for this branch and reporting period."
          points={(performance.data?.employees ?? []).slice(0, 8).map((employee) => ({
            label: employee.display_name.split(" ")[0],
            value: Number(employee.revenue),
            detail: `${Number(employee.overall_attainment).toFixed(0)}% target`,
          }))}
          valueFormatter={currency}
        />
      </section>

      <section className="mt-5">
        <BranchSalesLineChart
          title={`${branch?.name ?? "Branch"} daily sales`}
          subtitle="Daily completed-sales revenue using final customer prices."
          showProfit={false}
          loading={branchDetail.isPending && Boolean(branch)}
          points={(branchDetail.data?.daily_sales ?? []).map((day) => ({
            label: day.day,
            revenue: Number(day.revenue),
            transactions: day.transactions,
          }))}
        />
      </section>

      {branch && (
        <Link
          href={`/branches/${branch.id}`}
          className="noise group relative mt-5 block overflow-hidden rounded-[1.8rem] border border-white/10 bg-gradient-to-r from-[#641f0d] via-[#35140d] to-[#17100e] p-6 sm:p-8"
        >
          <div className="absolute -right-12 -top-20 h-64 w-64 rounded-full bg-[var(--brand)]/20 blur-3xl transition-transform duration-700 group-hover:scale-125" />
          <div className="relative flex flex-wrap items-center justify-between gap-5">
            <div>
              <p className="text-[10px] font-black uppercase tracking-[0.2em] text-orange-200/60">
                Assigned branch
              </p>
              <p className="mt-3 text-2xl font-black">{branch.name}</p>
              <p className="mt-2 text-xs text-orange-100/50">
                Open product demand, employee sales, stock requirements, and daily trends.
              </p>
            </div>
            <span className="button-primary">
              Explore full intelligence <Icon name="arrow" />
            </span>
          </div>
        </Link>
      )}

      <section className="content-grid">
        <article className="surface overflow-hidden rounded-[1.8rem]">
          <div className="panel-header">
            <div>
              <p className="text-base font-black">Employee contribution</p>
              <p className="muted mt-1 text-xs">Ranked by completed sales and targets</p>
            </div>
          </div>
          <div className="divide-y divide-[var(--line)]">
            {performance.data?.employees.map((employee) => (
              <div
                key={employee.user_id}
                className="ranked-row gap-4 p-5"
              >
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-[var(--brand)]/10 text-sm font-black text-[var(--brand-bright)]">
                  #{employee.rank}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-black">{employee.display_name}</p>
                  <p className="muted mt-1 text-[10px]">
                    {employee.employee_number} · {employee.transactions} sales
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-sm font-black">{currency(employee.revenue)}</p>
                  <p className="mt-1 text-[10px] text-[var(--success)]">
                    {employee.overall_attainment}%
                  </p>
                </div>
              </div>
            ))}
          </div>
        </article>
        <ManagerTeamAssistant
          branchId={branch?.id}
          branchName={branch?.name}
          periodStart={period.start}
          periodEnd={period.end}
          employees={performance.data?.employees ?? []}
        />
      </section>
    </>
  );
}
