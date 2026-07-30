"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { useState } from "react";
import { Icon, type IconName } from "@/components/icon";
import { AdvancedManagerDashboard } from "@/components/advanced-manager-dashboard";
import { BusinessAssistant } from "@/components/business-assistant";
import { EmployeeDashboard } from "@/components/workforce-dashboards";
import { AnimatedGrowthChart } from "@/components/animated-growth-chart";
import { ThemedSelect } from "@/components/themed-select";
import {
  BranchSalesLineChart,
  ProfitShareDonutChart,
} from "@/components/sales-intelligence-charts";
import { api } from "@/lib/api";
import type {
  Branch,
  BranchDetailReport,
  BranchSalesReport,
  CurrentUser,
  InventorySummary,
  ProductPage,
} from "@/lib/types";

const ease = [0.16, 1, 0.3, 1] as const;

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

function currency(value: number, compact = false) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
    notation: compact ? "compact" : "standard",
  }).format(value);
}

type MetricProps = {
  icon: IconName;
  label: string;
  value: string;
  detail: string;
  index: number;
};

function MetricCard({ icon, label, value, detail, index }: MetricProps) {
  return (
    <motion.article
      className="surface group relative overflow-hidden rounded-[1.7rem] p-5 sm:p-6"
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.14 + index * 0.06, duration: 0.55, ease }}
      whileHover={{ y: -4, transition: { duration: 0.2 } }}
    >
      <div className="absolute -right-12 -top-12 h-28 w-28 rounded-full bg-[var(--brand)]/0 blur-2xl transition-colors duration-500 group-hover:bg-[var(--brand)]/10" />
      <div className="flex items-center justify-between">
        <span className="grid h-10 w-10 place-items-center rounded-2xl border border-[var(--line)] bg-white/[.035] text-[var(--brand-bright)]">
          <Icon name={icon} size={18} />
        </span>
        <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
      </div>
      <p className="muted mt-6 text-xs font-bold">{label}</p>
      <p className="mt-2 text-3xl font-black tracking-[-0.05em] sm:text-4xl">{value}</p>
      <p className="muted mt-2 text-[11px]">{detail}</p>
    </motion.article>
  );
}

export function CompanyDashboard() {
  const period = monthPeriod();
  const [assistantBranchId, setAssistantBranchId] = useState("");
  const [salesChartBranchId, setSalesChartBranchId] = useState("");
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const products = useQuery({
    queryKey: ["products"],
    queryFn: () => api<ProductPage>("/products?limit=100"),
  });
  const salesReport = useQuery({
    queryKey: ["reports", "branches", period.start, period.end],
    queryFn: () =>
      api<BranchSalesReport>(
        `/reports/branches?period_start=${period.start}&period_end=${period.end}`,
      ),
    refetchInterval: 15_000,
  });
  const resolvedSalesChartBranchId = salesChartBranchId || branches.data?.[0]?.id || "";
  const selectedSalesChartBranch = branches.data?.find(
    (branch) => branch.id === resolvedSalesChartBranchId,
  );
  const branchDetail = useQuery({
    queryKey: [
      "reports",
      "branch",
      resolvedSalesChartBranchId,
      period.start,
      period.end,
    ],
    queryFn: () =>
      api<BranchDetailReport>(
        `/reports/branches/${resolvedSalesChartBranchId}?period_start=${period.start}&period_end=${period.end}`,
      ),
    enabled: Boolean(resolvedSalesChartBranchId),
    refetchInterval: 15_000,
  });
  const branchIds = branches.data?.map((branch) => branch.id) ?? [];
  const inventories = useQuery({
    queryKey: ["inventory", "summary", "company", branchIds],
    queryFn: () =>
      Promise.all(
        branchIds.map((branchId) =>
          api<InventorySummary>(`/inventory/summary?branch_id=${branchId}`),
        ),
      ),
    enabled: branchIds.length > 0,
    refetchInterval: 10_000,
  });

  const branchMetrics =
    branches.data?.map((branch, index) => {
      const summary = inventories.data?.[index];
      return {
        ...branch,
        units: Number(summary?.total_units ?? 0),
        value: Number(summary?.inventory_value ?? 0),
        skuCount: summary?.stocked_products ?? 0,
      };
    }) ?? [];
  const totalUnits = branchMetrics.reduce((sum, branch) => sum + branch.units, 0);
  const totalValue = branchMetrics.reduce((sum, branch) => sum + branch.value, 0);
  const maxUnits = Math.max(...branchMetrics.map((branch) => branch.units), 1);
  const firstName = me.data?.display_name.split(" ")[0] ?? "Operator";
  const selectedAssistantBranch = branches.data?.find(
    (branch) => branch.id === assistantBranchId,
  );

  const metrics = [
    {
      icon: "branch" as const,
      label: "Active branches",
      value: branches.isPending ? "—" : String(branchMetrics.length),
      detail: "All authorized locations online",
    },
    {
      icon: "package" as const,
      label: "Catalog products",
      value: products.isPending ? "—" : String(products.data?.items.length ?? 0),
      detail: "Electronics SKUs in active catalog",
    },
    {
      icon: "inventory" as const,
      label: "Units on hand",
      value: inventories.isPending ? "—" : totalUnits.toLocaleString("en-IN"),
      detail: "Available across branch locations",
    },
    {
      icon: "activity" as const,
      label: "Inventory value",
      value: inventories.isPending ? "—" : currency(totalValue, true),
      detail: "At weighted average acquisition cost",
    },
  ];

  return (
    <>
      <section className="relative overflow-hidden rounded-[2rem] border border-white/10 bg-gradient-to-br from-[#6e210f] via-[#3b170e] to-[#17100e] px-6 py-7 shadow-[0_30px_90px_rgba(0,0,0,.32)] sm:px-8 sm:py-9 xl:px-10">
        <div className="noise pointer-events-none absolute inset-0" />
        <motion.div
          className="absolute -right-16 -top-28 h-96 w-96 rounded-full bg-gradient-to-br from-[#ff8056] via-[#f0441d] to-[#661604] opacity-75 blur-[1px]"
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 0.75 }}
          transition={{ duration: 1.1, ease }}
        />
        <div className="absolute right-20 top-4 h-52 w-52 rounded-full border border-white/10" />
        <div className="absolute -bottom-32 right-[15%] h-72 w-72 rounded-full border border-white/[.07]" />

        <div className="relative z-10 grid gap-10 xl:grid-cols-[1fr_370px] xl:items-end">
          <div>
            <motion.p
              className="eyebrow text-orange-200"
              initial={{ opacity: 0, x: -12 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.5, ease }}
            >
              Live company view
            </motion.p>
            <motion.h1
              className="display-title mt-5 max-w-3xl text-5xl sm:text-6xl xl:text-7xl"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.05, duration: 0.7, ease }}
            >
              Good to see you,
              <br />
              <span className="text-orange-200">{firstName}.</span>
            </motion.h1>
            <motion.p
              className="mt-5 max-w-xl text-sm leading-6 text-orange-50/60 sm:text-base"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.13, duration: 0.6, ease }}
            >
              Your electronics operation is synchronized. Here is the current position across every
              authorized branch.
            </motion.p>
          </div>

          <motion.div
            className="relative rounded-3xl border border-white/15 bg-black/20 p-5 backdrop-blur-md"
            initial={{ opacity: 0, x: 24 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.16, duration: 0.65, ease }}
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[10px] font-black uppercase tracking-[0.2em] text-orange-100/55">
                  Network health
                </p>
                <p className="mt-2 text-xl font-black">Everything is moving.</p>
              </div>
              <span className="grid h-10 w-10 place-items-center rounded-2xl bg-white/10 text-orange-100">
                <Icon name="activity" />
              </span>
            </div>
            <div className="mt-5 flex items-end gap-1.5">
              {[35, 48, 42, 67, 54, 78, 71, 88, 81, 96, 86, 100].map((height, index) => (
                <motion.span
                  key={index}
                  className="flex-1 rounded-t-sm bg-orange-100/55"
                  initial={{ height: 0 }}
                  animate={{ height }}
                  transition={{ delay: 0.35 + index * 0.025, duration: 0.5, ease }}
                />
              ))}
            </div>
          </motion.div>
        </div>
      </section>

      <section className="metric-grid metric-grid-4 mt-5">
        {metrics.map((metric, index) => (
          <MetricCard key={metric.label} {...metric} index={index} />
        ))}
      </section>

      <section className="mt-5">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow">Verified sales intelligence</p>
            <h2 className="display-title mt-3 text-3xl">Company performance, calculated once.</h2>
          </div>
          <span className="chip">
            {period.start} to {period.end}
          </span>
        </div>
        <div className="metric-grid metric-grid-4">
          <MetricCard
            icon="sales"
            label="Revenue incl. GST"
            value={currency(Number(salesReport.data?.total_revenue ?? 0), true)}
            detail="Completed sales across authorized branches"
            index={0}
          />
          <MetricCard
            icon="target"
            label="Gross profit"
            value={currency(Number(salesReport.data?.total_gross_profit ?? 0), true)}
            detail={`COGS ${currency(Number(salesReport.data?.total_cost_of_goods ?? 0), true)}`}
            index={1}
          />
          <MetricCard
            icon="activity"
            label="Completed sales"
            value={String(salesReport.data?.total_completed_sales ?? 0)}
            detail={`${salesReport.data?.total_draft_sales ?? 0} drafts excluded`}
            index={2}
          />
          <MetricCard
            icon="spark"
            label="Gross margin"
            value={`${Number(salesReport.data?.gross_margin ?? 0).toFixed(1)}%`}
            detail="Calculated from net sales excluding GST"
            index={3}
          />
        </div>
      </section>

      <section className="mt-5">
        <AnimatedGrowthChart
          title="Company sales growth"
          subtitle="Revenue by branch, with profit contribution from verified completed sales."
          points={(salesReport.data?.branches ?? []).map((branch) => ({
            label: branch.branch_code,
            value: Number(branch.revenue),
            detail: `${currency(Number(branch.gross_profit), true)} profit`,
          }))}
          valueFormatter={(value) => currency(value, true)}
        />
      </section>

      <section className="mt-5">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="eyebrow">Branch trend intelligence</p>
            <h2 className="display-title mt-3 text-3xl">Sales movement and profit leaders.</h2>
          </div>
          <ThemedSelect
            className="w-full sm:max-w-64"
            buttonClassName="min-h-10 py-2 text-xs"
            value={resolvedSalesChartBranchId}
            onValueChange={setSalesChartBranchId}
            ariaLabel="Sales chart branch"
            options={(branches.data ?? []).map((branch) => ({
              value: branch.id,
              label: branch.name,
              description: branch.code,
            }))}
          />
        </div>
        <div className="content-grid xl:grid-cols-[1.35fr_.65fr]">
          <BranchSalesLineChart
            title={`${selectedSalesChartBranch?.name ?? "Selected branch"} daily sales`}
            subtitle="Animated daily revenue and gross profit from completed sales."
            loading={branchDetail.isPending && Boolean(resolvedSalesChartBranchId)}
            points={(branchDetail.data?.daily_sales ?? []).map((day) => ({
              label: day.day,
              revenue: Number(day.revenue),
              profit: Number(day.profit),
              transactions: day.transactions,
            }))}
          />
          <ProfitShareDonutChart
            title="Branch profit contribution"
            subtitle="Gross profit share shows which branch leads the company."
            points={(salesReport.data?.branches ?? []).map((branch) => ({
              label: branch.branch_name,
              shortLabel: branch.branch_code,
              value: Number(branch.gross_profit),
            }))}
          />
        </div>
      </section>

      <section className="content-grid xl:grid-cols-[1.35fr_.65fr]">
        <motion.article
          className="surface overflow-hidden rounded-[1.8rem]"
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.32, duration: 0.6, ease }}
        >
          <div className="panel-header flex-wrap">
            <div>
              <p className="text-base font-black">Branch pulse</p>
              <p className="muted mt-1 text-xs">Live stock coverage by authorized location</p>
            </div>
            <span className="chip">
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
              Real-time
            </span>
          </div>
          <div className="divide-y divide-[var(--line)] px-2 sm:px-4">
            {branchMetrics.map((branch, index) => (
              <motion.div
                key={branch.id}
                className="grid gap-4 px-3 py-5 sm:grid-cols-[1fr_1fr_auto] sm:items-center"
                initial={{ opacity: 0, x: -12 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.4 + index * 0.07, duration: 0.45, ease }}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-[#5d2113] to-[#211310] text-[var(--brand-bright)]">
                    <Icon name="branch" size={18} />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-extrabold">{branch.name}</p>
                    <p className="muted mt-1 text-[10px]">
                      {branch.code} · {branch.skuCount} stocked SKUs
                    </p>
                  </div>
                </div>
                <div>
                  <div className="mb-2 flex items-center justify-between text-[10px]">
                    <span className="muted">Stock position</span>
                    <span className="font-black">{branch.units.toLocaleString("en-IN")} units</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-white/[.06]">
                    <motion.div
                      className="h-full rounded-full bg-gradient-to-r from-[var(--brand)] to-[var(--accent)]"
                      initial={{ width: 0 }}
                      animate={{ width: `${Math.max((branch.units / maxUnits) * 100, 4)}%` }}
                      transition={{ delay: 0.5 + index * 0.06, duration: 0.8, ease }}
                    />
                  </div>
                </div>
                <div className="text-left sm:text-right">
                  <p className="text-sm font-black">{currency(branch.value, true)}</p>
                  <p className="mt-1 text-[9px] font-bold uppercase tracking-wider text-[var(--success)]">
                    Active
                  </p>
                </div>
              </motion.div>
            ))}
            {!branches.isPending && branchMetrics.length === 0 && (
              <p className="muted px-4 py-10 text-center text-sm">No authorized branches.</p>
            )}
          </div>
        </motion.article>

        <motion.aside
          className="surface rounded-[1.8rem] p-6"
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.38, duration: 0.6, ease }}
        >
          <p className="eyebrow">Operate</p>
          <h2 className="display-title mt-4 text-3xl">Move work forward.</h2>
          <p className="muted mt-3 text-xs leading-5">
            Jump directly into the workflows your team uses most.
          </p>
          <div className="mt-6 space-y-2">
            {[
              { href: "/inventory", icon: "inventory" as const, label: "Record stock movement" },
              { href: "/products", icon: "plus" as const, label: "Add catalog product" },
              { href: "/sales", icon: "sales" as const, label: "Complete a sale" },
            ].map((action) => (
              <Link
                key={action.href}
                href={action.href}
                className="group flex items-center gap-3 rounded-2xl border border-[var(--line)] bg-white/[.02] p-3.5 transition-colors hover:border-white/20 hover:bg-white/[.045]"
              >
                <span className="grid h-9 w-9 place-items-center rounded-xl bg-[var(--brand)]/10 text-[var(--brand-bright)]">
                  <Icon name={action.icon} size={16} />
                </span>
                <span className="flex-1 text-xs font-extrabold">{action.label}</span>
                <Icon
                  name="chevron"
                  size={15}
                  className="muted transition-transform group-hover:translate-x-1"
                />
              </Link>
            ))}
          </div>

          <div className="noise relative mt-5 overflow-hidden rounded-3xl bg-gradient-to-br from-[#5b1d0d] to-[#21110d] p-5">
            <Icon name="spark" className="text-orange-200" />
            <p className="mt-8 text-sm font-black">Live decisions, grounded in stock.</p>
            <p className="mt-2 text-[10px] leading-4 text-orange-100/50">
              Every balance is backed by an immutable movement.
            </p>
          </div>
        </motion.aside>
      </section>

      <section className="content-grid xl:grid-cols-[.85fr_1.15fr]">
        <article className="surface overflow-hidden rounded-[1.8rem]">
          <div className="panel-header flex-wrap">
            <div>
              <p className="text-base font-black">Branch sales command</p>
              <p className="muted mt-1 text-xs">
                Revenue, profit, and margin from completed sales
              </p>
            </div>
            <ThemedSelect
              className="w-full sm:max-w-56"
              buttonClassName="min-h-10 py-2 text-xs"
              value={assistantBranchId}
              onValueChange={setAssistantBranchId}
              ariaLabel="Assistant branch scope"
              options={[
                { value: "", label: "All branches", description: "Company-wide authorized scope" },
                ...(branches.data ?? []).map((branch) => ({
                  value: branch.id,
                  label: branch.name,
                  description: branch.code,
                })),
              ]}
            />
          </div>
          <div className="divide-y divide-[var(--line)]">
            {salesReport.data?.branches.map((branch, index) => (
              <motion.div
                className="grid gap-3 p-5 sm:grid-cols-[1fr_auto] sm:items-center"
                key={branch.branch_id}
                initial={{ opacity: 0, x: -12 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.08 * index, duration: 0.4, ease }}
              >
                <div>
                  <p className="text-sm font-black">{branch.branch_name}</p>
                  <p className="muted mt-1 text-[10px]">
                    {branch.branch_code} · {branch.completed_sales} completed sales ·{" "}
                    {Number(branch.units).toLocaleString("en-IN")} units
                  </p>
                  <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/[.06]">
                    <motion.div
                      className="h-full rounded-full bg-gradient-to-r from-[var(--brand)] to-[var(--accent)]"
                      initial={{ width: 0 }}
                      animate={{
                        width: `${Math.max(
                          (Number(branch.revenue) /
                            Math.max(
                              ...salesReport.data.branches.map((item) =>
                                Number(item.revenue),
                              ),
                              1,
                            )) *
                            100,
                          3,
                        )}%`,
                      }}
                      transition={{ delay: 0.18 + index * 0.06, duration: 0.7, ease }}
                    />
                  </div>
                </div>
                <div className="text-left sm:text-right">
                  <p className="text-sm font-black">{currency(Number(branch.revenue), true)}</p>
                  <p className="mt-1 text-[10px] text-[var(--success)]">
                    {currency(Number(branch.gross_profit), true)} profit ·{" "}
                    {Number(branch.gross_margin).toFixed(1)}%
                  </p>
                </div>
              </motion.div>
            ))}
            {!salesReport.isPending && !salesReport.data?.branches.length && (
              <p className="muted p-8 text-center text-sm">No completed sales in this period.</p>
            )}
          </div>
          <div className="border-t border-[var(--line)] p-5">
            <p className="text-[10px] leading-5 text-[var(--muted)]">
              Security boundary: the API calculates this data after tenant, role, permission, and
              branch authorization. The language model receives only that verified snapshot.
            </p>
          </div>
        </article>

        <BusinessAssistant
          key={assistantBranchId || "all-branches"}
          periodStart={period.start}
          periodEnd={period.end}
          branchId={assistantBranchId || undefined}
          branchName={selectedAssistantBranch?.name ?? "All authorized branches"}
        />
      </section>

      <motion.section
        className="mt-5"
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.44, duration: 0.6, ease }}
      >
        <div className="mb-4 flex items-end justify-between">
          <div>
            <p className="text-base font-black">Electronics catalog</p>
            <p className="muted mt-1 text-xs">High-value products across your network</p>
          </div>
          <Link href="/products" className="text-xs font-extrabold text-[var(--brand-bright)]">
            View all →
          </Link>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {products.data?.items.slice(0, 4).map((product, index) => (
            <motion.article
              key={product.id}
              className="surface group overflow-hidden rounded-3xl p-4"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5 + index * 0.05, ease }}
              whileHover={{ y: -3 }}
            >
              <div className="relative h-28 overflow-hidden rounded-2xl bg-gradient-to-br from-[#3a1710] to-[#120e0c]">
                <div className="absolute -right-6 -top-8 h-28 w-28 rounded-full bg-[var(--brand)]/25 blur-2xl transition-transform duration-500 group-hover:scale-125" />
                <div className="absolute inset-0 grid place-items-center">
                  <Icon name="cube" size={36} className="text-orange-100/70" />
                </div>
                <span className="absolute left-3 top-3 rounded-full border border-white/10 bg-black/20 px-2 py-1 text-[8px] font-black uppercase tracking-wider text-white/60">
                  {product.sku.split("-")[0]}
                </span>
              </div>
              <p className="mt-4 truncate text-sm font-extrabold">{product.name}</p>
              <div className="mt-2 flex items-center justify-between">
                <p className="text-sm font-black">{currency(Number(product.selling_price))}</p>
                <span className="text-[9px] font-bold uppercase tracking-wider text-[var(--success)]">
                  In stock
                </span>
              </div>
            </motion.article>
          ))}
        </div>
      </motion.section>
    </>
  );
}

export default function DashboardPage() {
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  if (!me.data) {
    return <div className="skeleton h-[520px]" />;
  }
  if (
    me.data.permissions.includes("performance.self") &&
    !me.data.permissions.includes("performance.read")
  ) {
    return <EmployeeDashboard user={me.data} />;
  }
  if (
    me.data.permissions.includes("performance.read") &&
    !me.data.permissions.includes("branches.all")
  ) {
    return <AdvancedManagerDashboard user={me.data} />;
  }
  return <CompanyDashboard />;
}
