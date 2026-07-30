"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { translate, type TranslationKey } from "@/lib/i18n";
import type { CurrentUser } from "@/lib/types";
import { useUiStore } from "@/store/ui";
import { GlobalVoiceAssistant } from "./global-voice-assistant";
import { Icon, type IconName } from "./icon";
import { LanguageSwitcher } from "./language-switcher";
import { LiveStatus } from "./live-events";

const links: ReadonlyArray<{
  href: string;
  labelKey: TranslationKey;
  icon: IconName;
  permission?: string;
  anyPermission?: string[];
  adminOnly?: boolean;
}> = [
  { href: "/dashboard", labelKey: "overview", icon: "dashboard" },
  {
    href: "/products",
    labelKey: "products",
    icon: "package",
    permission: "catalog.write",
    adminOnly: true,
  },
  { href: "/inventory", labelKey: "inventory", icon: "inventory", permission: "inventory.read" },
  { href: "/sales", labelKey: "sales", icon: "sales", permission: "sales.create" },
  { href: "/billing", labelKey: "billing", icon: "report", permission: "receipts.read" },
  {
    href: "/team",
    labelKey: "team",
    icon: "team",
    anyPermission: ["performance.read", "employees.manage"],
  },
  {
    href: "/reports",
    labelKey: "reports",
    icon: "report",
    anyPermission: ["reports.company", "performance.read"],
  },
];

function Brand() {
  const language = useUiStore((state) => state.language);

  return (
    <Link
      href="/dashboard"
      className="group flex min-w-0 items-center gap-3"
      aria-label="StockHub home"
    >
      <span className="relative grid h-10 w-10 shrink-0 place-items-center overflow-hidden rounded-[14px] bg-[var(--brand)] text-sm font-black text-white shadow-[0_10px_28px_rgba(255,76,31,.24)] transition-transform duration-300 group-hover:rotate-[-4deg] group-hover:scale-105">
        S
        <span className="absolute -right-2 -top-2 h-5 w-5 rounded-full border border-white/30" />
      </span>
      <span className="min-w-0">
        <span className="block text-[15px] font-black tracking-[-0.03em]">StockHub</span>
        <span className="muted block truncate text-[9px] font-bold uppercase tracking-[0.24em]">
          {translate(language, "intelligenceOs")}
        </span>
      </span>
    </Link>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [loggingOut, setLoggingOut] = useState(false);
  const language = useUiStore((state) => state.language);
  const user = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });

  useEffect(() => {
    if (user.error instanceof ApiError && user.error.status === 401) {
      const next = pathname.startsWith("/approval-actions/")
        ? `?next=${encodeURIComponent(pathname)}`
        : "";
      router.replace(`/login${next}`);
    }
  }, [pathname, router, user.error]);

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  async function logout() {
    setLoggingOut(true);
    try {
      await api("/auth/logout", { method: "POST" });
      queryClient.clear();
      router.replace("/login");
      router.refresh();
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 401) {
        queryClient.clear();
        router.replace("/login");
        router.refresh();
      }
    } finally {
      setLoggingOut(false);
    }
  }

  function goBack() {
    if (pathname === "/dashboard" || window.history.length <= 1) {
      router.push("/dashboard");
      return;
    }
    router.back();
  }

  if (user.isPending) {
    return (
      <main className="relative grid min-h-screen place-items-center overflow-hidden">
        <div className="absolute h-72 w-72 rounded-full bg-[var(--brand)]/10 blur-[90px]" />
        <motion.div
          className="relative flex flex-col items-center gap-5"
          initial={{ opacity: 0, scale: 0.94 }}
          animate={{ opacity: 1, scale: 1 }}
        >
          <div className="relative grid h-16 w-16 place-items-center rounded-[22px] bg-[var(--brand)] text-xl font-black shadow-[0_20px_60px_rgba(255,76,31,.3)]">
            S
            <motion.span
              className="absolute inset-[-6px] rounded-[27px] border border-[var(--brand)]/30"
              animate={{ scale: [1, 1.14, 1], opacity: [0.7, 0, 0.7] }}
              transition={{ duration: 1.8, repeat: Infinity, ease: "easeOut" }}
            />
          </div>
          <div className="text-center">
            <p className="font-bold">Opening secure workspace</p>
            <p className="muted mt-1 text-xs">Syncing your authorized branch data…</p>
          </div>
        </motion.div>
      </main>
    );
  }

  if (!user.data) {
    if (user.error && !(user.error instanceof ApiError && user.error.status === 401)) {
      return (
        <main className="grid min-h-screen place-items-center p-6">
          <div className="surface max-w-md rounded-3xl p-8 text-center">
            <Icon name="activity" className="mx-auto text-[var(--danger)]" size={28} />
            <h1 className="mt-4 text-xl font-black">Workspace unavailable</h1>
            <p className="muted mt-2 text-sm">
              We could not load your secure session. Check the API connection and try again.
            </p>
            <button className="button-primary mt-6" onClick={() => void user.refetch()}>
              Try again
            </button>
          </div>
        </main>
      );
    }
    return null;
  }

  const visibleLinks = links.filter(
    (link) =>
      (!link.permission || user.data.permissions.includes(link.permission)) &&
      (!link.adminOnly || user.data.permissions.includes("branches.all")) &&
      (!link.anyPermission ||
        link.anyPermission.some((permission) => user.data.permissions.includes(permission))),
  );
  const activeLink =
    visibleLinks.find(
      (link) =>
        pathname === link.href ||
        pathname.startsWith(`${link.href}/`) ||
        (link.href === "/reports" && pathname.startsWith("/branches/")),
    ) ??
    visibleLinks[0];
  const initials = user.data.display_name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  const role = user.data.permissions.includes("branches.all")
    ? "Executive control"
    : user.data.permissions.includes("performance.read")
      ? "Branch manager"
      : "Branch employee";

  return (
    <div className="workspace-layout relative min-h-screen">
      <div className="app-grid pointer-events-none fixed inset-0 opacity-50" />

      <aside className="workspace-sidebar glass z-30 border-x-0 border-t-0 lg:flex lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex h-[68px] items-center justify-between px-5 lg:h-auto lg:px-7 lg:py-7">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              className="button-ghost min-h-9 shrink-0 p-2 lg:hidden"
              onClick={goBack}
              aria-label={translate(language, "back")}
              title={translate(language, "back")}
            >
              <Icon name="chevron" size={16} className="rotate-90" />
            </button>
            <Brand />
          </div>
          <div className="flex items-center gap-2">
            <div className="lg:hidden">
              <LanguageSwitcher compact />
            </div>
            <LiveStatus compact />
          </div>
        </div>

        <nav
          className="glass fixed inset-x-0 bottom-0 z-40 flex gap-1 overflow-x-auto border-x-0 border-b-0 px-2 pb-[max(.55rem,env(safe-area-inset-bottom))] pt-2 shadow-[0_-18px_50px_rgba(0,0,0,.28)] lg:static lg:mt-2 lg:flex-col lg:gap-2 lg:overflow-visible lg:border-0 lg:bg-transparent lg:px-5 lg:pb-4 lg:pt-0 lg:shadow-none lg:backdrop-blur-none"
          aria-label="Primary navigation"
        >
          {visibleLinks.map((link) => {
            const active =
              pathname === link.href ||
              pathname.startsWith(`${link.href}/`) ||
              (link.href === "/reports" && pathname.startsWith("/branches/"));
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={active ? "page" : undefined}
                className={`group relative flex min-w-[4.5rem] flex-1 flex-col items-center gap-1.5 rounded-2xl px-2 py-2 text-[9px] font-bold transition-colors lg:min-w-fit lg:flex-row lg:gap-3 lg:px-4 lg:py-3.5 lg:text-sm ${
                  active
                    ? "bg-[var(--brand)]/12 text-[var(--brand-bright)] lg:bg-[var(--brand)] lg:text-white lg:shadow-[0_12px_30px_rgba(255,76,31,.2)]"
                    : "text-[var(--ink-muted)] hover:bg-white/[.045] hover:text-[var(--ink)]"
                }`}
              >
                <Icon
                  name={link.icon}
                  className={active ? "text-white" : "transition-colors group-hover:text-[var(--brand-bright)]"}
                />
                {translate(language, link.labelKey)}
                {active && (
                  <motion.span
                    layoutId="active-nav-indicator"
                    className="absolute bottom-0 h-0.5 w-6 rounded-full bg-[var(--brand-bright)] lg:static lg:ml-auto lg:h-1.5 lg:w-1.5 lg:bg-white"
                    transition={{ type: "spring", stiffness: 500, damping: 34 }}
                  />
                )}
              </Link>
            );
          })}
        </nav>

        <div className="mx-5 mt-auto hidden pb-5 lg:block">
          <div className="noise mb-4 overflow-hidden rounded-3xl border border-[var(--line)] bg-gradient-to-br from-[#3d1c13] to-[#171110] p-4">
            <div className="flex items-center gap-2 text-[var(--brand-bright)]">
              <Icon name="spark" size={15} />
              <span className="text-[10px] font-black uppercase tracking-[0.18em]">
                {translate(language, "aiSignal")}
              </span>
            </div>
            <p className="mt-3 text-sm font-bold leading-snug">
              {translate(language, "synchronized")}
            </p>
            <p className="muted mt-1 text-[11px] leading-relaxed">
              {translate(language, "liveScope")}
            </p>
          </div>

          <div className="flex items-center gap-3 rounded-2xl border border-[var(--line)] bg-white/[.025] p-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[var(--brand)] to-[#8f2612] text-xs font-black">
              {initials}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-extrabold">{user.data.display_name}</p>
              <p className="muted mt-0.5 truncate text-[10px]">{role}</p>
            </div>
            <button
              className="button-ghost min-h-9 p-2"
              onClick={() => void logout()}
              disabled={loggingOut}
              aria-label="Sign out"
              title="Sign out"
            >
              <Icon name="logout" size={16} />
            </button>
          </div>
        </div>
      </aside>

      <div className="workspace-content relative z-10 min-w-0">
        <header className="workspace-header glass z-20 hidden h-[76px] items-center justify-between border-x-0 border-t-0 px-7 lg:flex xl:px-10">
          <div className="flex items-center gap-4">
            <button
              type="button"
              className="button-ghost gap-2 px-3 py-2 text-[10px]"
              onClick={goBack}
              aria-label={translate(language, "back")}
            >
              <Icon name="chevron" size={14} className="rotate-90" />
              {translate(language, "back")}
            </button>
            <div>
              <p className="muted text-[10px] font-bold uppercase tracking-[0.18em]">
                {translate(language, "enterpriseOperations")}
              </p>
              <p className="mt-1 text-sm font-extrabold">
                {translate(language, activeLink.labelKey)}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <LanguageSwitcher />
            <span className="chip">
              <Icon name="shield" size={14} className="text-[var(--success)]" />
              {translate(language, "securedSession")}
            </span>
            <LiveStatus />
          </div>
        </header>

        <AnimatePresence mode="wait">
          <motion.main
            key={pathname}
            className="workspace-main relative mx-auto w-full max-w-[1600px]"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
          >
            {children}
          </motion.main>
        </AnimatePresence>
      </div>
      <GlobalVoiceAssistant user={user.data} />
    </div>
  );
}
