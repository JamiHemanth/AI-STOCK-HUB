"use client";

import { motion } from "framer-motion";
import { useId } from "react";

type LinePoint = {
  label: string;
  revenue: number;
  profit?: number;
  transactions?: number;
};

type DonutPoint = {
  label: string;
  shortLabel?: string;
  value: number;
};

const palette = ["#ff6a3d", "#ffc15c", "#5de0a4", "#7ea7ff", "#b38cff", "#ff7eaa"];

function money(value: number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
    notation: "compact",
  }).format(value);
}

function shortDate(value: string) {
  const date = new Date(`${value}T00:00:00`);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}

function linePath(values: number[], width: number, height: number, maximum: number) {
  if (!values.length) return "";
  return values
    .map((value, index) => {
      const x = values.length === 1 ? width / 2 : (index / (values.length - 1)) * width;
      const y = height - (value / maximum) * height;
      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
}

export function BranchSalesLineChart({
  title,
  subtitle,
  points,
  loading = false,
  showProfit = true,
}: {
  title: string;
  subtitle: string;
  points: LinePoint[];
  loading?: boolean;
  showProfit?: boolean;
}) {
  const gradientId = useId().replace(/:/g, "");
  const chartWidth = 760;
  const chartHeight = 230;
  const maximum = Math.max(...points.flatMap((point) => [point.revenue, point.profit ?? 0]), 1);
  const revenuePath = linePath(
    points.map((point) => point.revenue),
    chartWidth,
    chartHeight,
    maximum,
  );
  const profitPath = linePath(
    points.map((point) => point.profit ?? 0),
    chartWidth,
    chartHeight,
    maximum,
  );
  const areaPath = revenuePath
    ? `${revenuePath} L ${chartWidth} ${chartHeight} L 0 ${chartHeight} Z`
    : "";
  const totalRevenue = points.reduce((sum, point) => sum + point.revenue, 0);
  const totalProfit = points.reduce((sum, point) => sum + (point.profit ?? 0), 0);

  return (
    <motion.article
      className="surface overflow-hidden rounded-[1.8rem] p-5 sm:p-6"
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55 }}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-base font-black">{title}</p>
          <p className="muted mt-1 text-xs">{subtitle}</p>
        </div>
        <span className="chip">
          <motion.span
            className="h-1.5 w-1.5 rounded-full bg-[var(--success)]"
            animate={{ opacity: [0.35, 1, 0.35], scale: [0.8, 1.2, 0.8] }}
            transition={{ duration: 1.8, repeat: Infinity }}
          />
          Live verified data
        </span>
      </div>

      <div className={`mt-5 grid gap-3 ${showProfit ? "grid-cols-2" : "grid-cols-1"}`}>
        <div className="rounded-2xl border border-[var(--line)] bg-white/[.025] p-3">
          <p className="muted text-[9px] font-black uppercase tracking-[.14em]">Revenue</p>
          <p className="mt-1 text-lg font-black text-[#ff8a63]">{money(totalRevenue)}</p>
        </div>
        {showProfit && (
          <div className="rounded-2xl border border-[var(--line)] bg-white/[.025] p-3">
            <p className="muted text-[9px] font-black uppercase tracking-[.14em]">Gross profit</p>
            <p className="mt-1 text-lg font-black text-[var(--success)]">{money(totalProfit)}</p>
          </div>
        )}
      </div>

      <div className="mt-5 overflow-x-auto">
        {loading ? (
          <div className="grid h-72 place-items-center">
            <motion.span
              className="h-8 w-8 rounded-full border-2 border-[var(--brand)] border-t-transparent"
              animate={{ rotate: 360 }}
              transition={{ duration: 0.8, repeat: Infinity, ease: "linear" }}
            />
          </div>
        ) : points.length ? (
          <svg
            className="min-w-[620px] overflow-visible"
            viewBox="-54 -14 842 292"
            role="img"
            aria-label={
              showProfit
                ? `${title}. Revenue ${money(totalRevenue)} and gross profit ${money(totalProfit)}.`
                : `${title}. Revenue ${money(totalRevenue)}.`
            }
          >
            <defs>
              <linearGradient id={`${gradientId}-area`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#ff6a3d" stopOpacity=".28" />
                <stop offset="100%" stopColor="#ff6a3d" stopOpacity="0" />
              </linearGradient>
            </defs>
            {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
              const y = chartHeight * ratio;
              return (
                <g key={ratio}>
                  <line
                    x1="0"
                    x2={chartWidth}
                    y1={y}
                    y2={y}
                    stroke="currentColor"
                    className="text-white/[.08]"
                    strokeDasharray="4 7"
                  />
                  <text
                    x="-10"
                    y={y + 4}
                    textAnchor="end"
                    className="fill-[var(--muted)] text-[9px]"
                  >
                    {money(maximum * (1 - ratio))}
                  </text>
                </g>
              );
            })}
            <motion.path
              d={areaPath}
              fill={`url(#${gradientId}-area)`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.8 }}
            />
            <motion.path
              d={revenuePath}
              fill="none"
              stroke="#ff6a3d"
              strokeWidth="4"
              strokeLinecap="round"
              strokeLinejoin="round"
              initial={{ pathLength: 0 }}
              animate={{ pathLength: 1 }}
              transition={{ duration: 1.05, ease: [0.16, 1, 0.3, 1] }}
            />
            {showProfit && (
              <motion.path
                d={profitPath}
                fill="none"
                stroke="#5de0a4"
                strokeWidth="3"
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray="7 7"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 1.05, delay: 0.18, ease: [0.16, 1, 0.3, 1] }}
              />
            )}
            {points.map((point, index) => {
              const x =
                points.length === 1 ? chartWidth / 2 : (index / (points.length - 1)) * chartWidth;
              const y = chartHeight - (point.revenue / maximum) * chartHeight;
              const showLabel =
                points.length <= 8 || index === 0 || index === points.length - 1 || index % 3 === 0;
              return (
                <g key={`${point.label}-${index}`}>
                  <motion.circle
                    cx={x}
                    cy={y}
                    r="5"
                    fill="#16100e"
                    stroke="#ff8a63"
                    strokeWidth="3"
                    initial={{ opacity: 0, scale: 0 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.35 + index * 0.035 }}
                  >
                    <title>
                      {shortDate(point.label)}: {money(point.revenue)} revenue
                      {showProfit ? `, ${money(point.profit ?? 0)} profit` : ""},{" "}
                      {point.transactions ?? 0} transactions
                    </title>
                  </motion.circle>
                  {showLabel && (
                    <text
                      x={x}
                      y={chartHeight + 24}
                      textAnchor="middle"
                      className="fill-[var(--muted)] text-[9px]"
                    >
                      {shortDate(point.label)}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        ) : (
          <div className="grid h-72 place-items-center rounded-2xl border border-dashed border-[var(--line)]">
            <p className="muted text-sm">No completed sales for this branch in this period.</p>
          </div>
        )}
      </div>
      <div className="mt-2 flex flex-wrap gap-4 text-[10px] font-bold text-[var(--muted)]">
        <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 bg-[#ff6a3d]" /> Revenue
        </span>
        {showProfit && <span className="flex items-center gap-2">
          <span className="h-0.5 w-5 border-t-2 border-dashed border-[#5de0a4]" /> Gross profit
        </span>}
        <span className="ml-auto">Hover a point for daily details</span>
      </div>
    </motion.article>
  );
}

export function ProfitShareDonutChart({
  title,
  subtitle,
  points,
}: {
  title: string;
  subtitle: string;
  points: DonutPoint[];
}) {
  const ranked = points
    .map((point) => ({ ...point, value: Math.max(point.value, 0) }))
    .sort((left, right) => right.value - left.value);
  const total = ranked.reduce((sum, point) => sum + point.value, 0);
  const circumference = 2 * Math.PI * 76;
  const segments = ranked.map((point, index) => ({
    ...point,
    share: total > 0 ? point.value / total : 0,
    offset:
      total > 0
        ? ranked.slice(0, index).reduce((sum, previous) => sum + previous.value, 0) / total
        : 0,
  }));

  return (
    <motion.article
      className="surface overflow-hidden rounded-[1.8rem] p-5 sm:p-6"
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55, delay: 0.08 }}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-base font-black">{title}</p>
          <p className="muted mt-1 text-xs">{subtitle}</p>
        </div>
        <span className="chip">Admin view</span>
      </div>

      {total > 0 ? (
        <>
          <div className="relative mx-auto mt-5 aspect-square w-full max-w-[250px]">
            <svg
              viewBox="0 0 200 200"
              className="-rotate-90"
              role="img"
              aria-label={`${title}. ${ranked[0]?.label ?? "No branch"} contributes the most profit.`}
            >
              <circle cx="100" cy="100" r="76" fill="none" stroke="white" strokeOpacity=".06" strokeWidth="25" />
              {segments.map((point, index) => {
                return (
                  <motion.circle
                    key={point.label}
                    cx="100"
                    cy="100"
                    r="76"
                    fill="none"
                    stroke={palette[index % palette.length]}
                    strokeWidth="25"
                    strokeLinecap="butt"
                    initial={{ strokeDasharray: `0 ${circumference}`, opacity: 0 }}
                    animate={{
                      strokeDasharray: `${point.share * circumference} ${circumference}`,
                      opacity: 1,
                    }}
                    transition={{ duration: 0.85, delay: 0.12 + index * 0.08 }}
                    strokeDashoffset={-point.offset * circumference}
                  >
                    <title>
                      {point.label}: {money(point.value)} ({(point.share * 100).toFixed(1)}%)
                    </title>
                  </motion.circle>
                );
              })}
            </svg>
            <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">
              <div>
                <p className="muted text-[9px] font-black uppercase tracking-[.14em]">Total profit</p>
                <p className="mt-1 text-2xl font-black">{money(total)}</p>
                <p className="mt-1 text-[10px] font-bold text-[var(--success)]">
                  Top: {ranked[0]?.shortLabel ?? ranked[0]?.label}
                </p>
              </div>
            </div>
          </div>

          <div className="mt-4 space-y-2">
            {ranked.map((point, index) => (
              <motion.div
                key={point.label}
                className="flex items-center gap-3 rounded-xl border border-[var(--line)] bg-white/[.02] px-3 py-2.5"
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.25 + index * 0.05 }}
              >
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: palette[index % palette.length] }}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-black">
                    {index + 1}. {point.label}
                  </p>
                  <p className="muted mt-0.5 text-[9px]">
                    {((point.value / total) * 100).toFixed(1)}% of company profit
                  </p>
                </div>
                <p className="text-xs font-black">{money(point.value)}</p>
              </motion.div>
            ))}
          </div>
        </>
      ) : (
        <div className="mt-5 grid h-72 place-items-center rounded-2xl border border-dashed border-[var(--line)]">
          <p className="muted px-5 text-center text-sm">
            Profit share will appear after completed sales are recorded.
          </p>
        </div>
      )}
    </motion.article>
  );
}
