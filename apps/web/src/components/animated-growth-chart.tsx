"use client";

import { motion } from "framer-motion";
import { Icon } from "./icon";

export type GrowthPoint = {
  label: string;
  value: number;
  detail?: string;
};

export function AnimatedGrowthChart({
  title,
  subtitle,
  points,
  valueFormatter = (value) => value.toLocaleString("en-IN"),
}: {
  title: string;
  subtitle: string;
  points: GrowthPoint[];
  valueFormatter?: (value: number) => string;
}) {
  const safePoints = points.length ? points : [{ label: "No activity", value: 0 }];
  const max = Math.max(...safePoints.map((point) => point.value), 1);

  return (
    <article className="surface chart-panel overflow-hidden rounded-[1.8rem]">
      <div className="panel-header">
        <div>
          <div className="flex items-center gap-2">
            <Icon name="activity" className="text-[var(--brand-bright)]" size={17} />
            <p className="text-base font-black">{title}</p>
          </div>
          <p className="muted mt-1 text-xs">{subtitle}</p>
        </div>
        <span className="chip">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--success)]" />
          Live
        </span>
      </div>
      <div className="overflow-x-auto px-4 pb-5 pt-7 sm:px-6">
        <div
          className="grid min-h-64 items-end gap-3"
          style={{
            minWidth: `${Math.max(safePoints.length * 112, 520)}px`,
            gridTemplateColumns: `repeat(${safePoints.length}, minmax(86px, 1fr))`,
          }}
          role="img"
          aria-label={`${title}. ${safePoints
            .map((point) => `${point.label}: ${valueFormatter(point.value)}`)
            .join(", ")}`}
        >
          {safePoints.map((point, index) => {
            const height = point.value > 0 ? Math.max((point.value / max) * 150, 8) : 3;
            return (
              <div className="flex h-full min-w-0 flex-col justify-end" key={`${point.label}-${index}`}>
                <motion.p
                  className="mb-2 truncate text-center text-[10px] font-black text-[var(--ink-soft)]"
                  initial={{ opacity: 0, y: 5 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.16 + index * 0.07 }}
                >
                  {valueFormatter(point.value)}
                </motion.p>
                <div className="relative flex h-[150px] items-end overflow-hidden rounded-t-2xl bg-white/[.025]">
                  <motion.div
                    className="relative w-full rounded-t-2xl bg-gradient-to-t from-[#a7270f] via-[var(--brand)] to-[var(--accent)] shadow-[0_-12px_35px_rgba(255,90,44,.2)]"
                    initial={{ height: 0, opacity: 0.35 }}
                    animate={{ height, opacity: 1 }}
                    transition={{
                      delay: 0.12 + index * 0.07,
                      duration: 0.75,
                      type: "spring",
                      stiffness: 95,
                      damping: 17,
                    }}
                  >
                    <motion.span
                      className="absolute inset-x-0 top-0 h-px bg-orange-100"
                      animate={{ opacity: [0.35, 1, 0.35] }}
                      transition={{ duration: 2.2, repeat: Infinity, delay: index * 0.12 }}
                    />
                  </motion.div>
                </div>
                <p className="mt-3 truncate text-center text-[10px] font-black">{point.label}</p>
                <p className="muted mt-1 truncate text-center text-[9px]">{point.detail ?? "Verified"}</p>
              </div>
            );
          })}
        </div>
      </div>
    </article>
  );
}
