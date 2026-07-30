"use client";

import { useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { Icon } from "@/components/icon";
import { api, ApiError } from "@/lib/api";

const ease = [0.16, 1, 0.3, 1] as const;

function SignalVisual() {
  const products = [
    { label: "Mobile", value: "58 units", icon: "▯" },
    { label: "Audio", value: "82 units", icon: "◖" },
    { label: "Computing", value: "56 units", icon: "⌁" },
  ];

  return (
    <div className="login-signal relative mt-8 w-full max-w-[680px]">
      <motion.div
        className="pointer-events-none absolute left-[14%] top-0 h-56 w-56 rounded-full bg-[#ff4b24]/35 blur-[60px]"
        animate={{ scale: [1, 1.12, 1], x: [0, 10, 0] }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
      />
      <motion.div
        className="surface-raised noise relative mx-auto w-[88%] overflow-hidden rounded-[2.2rem] p-6 sm:p-8"
        initial={{ opacity: 0, y: 28, rotate: -1 }}
        animate={{ opacity: 1, y: 0, rotate: 0 }}
        transition={{ duration: 0.8, delay: 0.2, ease }}
      >
        <div className="absolute -right-16 -top-20 h-64 w-64 rounded-full border border-white/10 bg-gradient-to-br from-[#ff7345] to-[#551607] opacity-90" />
        <div className="absolute right-12 top-7 h-36 w-36 rounded-full border border-white/15" />
        <div className="relative flex items-start justify-between">
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-orange-200/70">
              Live inventory value
            </p>
            <p className="mt-3 text-4xl font-black tracking-[-0.06em] sm:text-5xl">₹1.28Cr</p>
            <div className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-black/20 px-3 py-1 text-[10px] font-bold text-orange-100">
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
              Across 3 branches
            </div>
          </div>
          <Icon name="activity" size={25} className="relative text-white/80" />
        </div>
        <div className="relative mt-9 flex h-16 items-end gap-2">
          {[34, 49, 42, 67, 52, 73, 62, 88, 79, 96, 84, 100].map((height, index) => (
            <motion.span
              key={index}
              className="flex-1 rounded-t-sm bg-gradient-to-t from-white/20 to-orange-200/80"
              initial={{ height: 0 }}
              animate={{ height: `${height}%` }}
              transition={{ duration: 0.65, delay: 0.45 + index * 0.035, ease }}
            />
          ))}
        </div>
      </motion.div>

      <div className="relative z-10 mt-3 grid grid-cols-3 gap-2 sm:gap-3">
        {products.map((product, index) => (
          <motion.div
            key={product.label}
            className="glass rounded-2xl p-3 sm:p-4"
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.72 + index * 0.08, ease }}
          >
            <div className="flex items-center justify-between">
              <span className="grid h-8 w-8 place-items-center rounded-xl bg-white/[.06] text-lg">
                {product.icon}
              </span>
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
            </div>
            <p className="mt-3 truncate text-xs font-extrabold">{product.label}</p>
            <p className="muted mt-1 text-[10px]">{product.value}</p>
          </motion.div>
        ))}
      </div>
    </div>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const existingDeviceId = localStorage.getItem("stockhub_device_id");
    const deviceId = existingDeviceId ?? crypto.randomUUID();
    if (!existingDeviceId) localStorage.setItem("stockhub_device_id", deviceId);
    try {
      await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          tenant: form.get("tenant"),
          email: form.get("email"),
          password: form.get("password"),
          device_id: deviceId,
        }),
      });
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      const requestedPath = new URLSearchParams(window.location.search).get("next");
      const safePath =
        requestedPath?.startsWith("/") && !requestedPath.startsWith("//")
          ? requestedPath
          : "/dashboard";
      router.replace(safePath);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to sign in.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="relative min-h-[100svh] overflow-x-hidden bg-[#0b0807] xl:grid xl:grid-cols-[minmax(0,1.12fr)_minmax(420px,.88fr)]">
      <div className="app-grid pointer-events-none absolute inset-0 opacity-30" />

      <section className="login-showcase noise relative hidden min-h-[100svh] overflow-hidden border-r border-white/10 bg-gradient-to-br from-[#3f170f] via-[#1c0e0a] to-[#0c0908] p-8 xl:flex xl:flex-col xl:p-12">
        <motion.div
          className="relative z-10 flex items-center gap-3"
          initial={{ opacity: 0, y: -12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, ease }}
        >
          <span className="grid h-10 w-10 place-items-center rounded-[14px] bg-[var(--brand)] text-sm font-black shadow-[0_14px_34px_rgba(255,76,31,.32)]">
            S
          </span>
          <div>
            <p className="text-sm font-black tracking-[-0.03em]">StockHub AI</p>
            <p className="text-[9px] font-bold uppercase tracking-[0.25em] text-white/40">
              Operations intelligence
            </p>
          </div>
        </motion.div>

        <div className="relative z-10 my-auto py-8">
          <motion.p
            className="eyebrow"
            initial={{ opacity: 0, x: -14 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.08, duration: 0.55, ease }}
          >
            Every signal. One view.
          </motion.p>
          <motion.h1
            className="login-hero-title display-title mt-5 max-w-3xl text-6xl text-white xl:text-[5.25rem]"
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.12, duration: 0.75, ease }}
          >
            Inventory,
            <br />
            <span className="text-[var(--brand-bright)]">in motion.</span>
          </motion.h1>
          <motion.p
            className="mt-6 max-w-xl text-base leading-7 text-white/55"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.22, duration: 0.65, ease }}
          >
            Turn every branch, product, movement, and sale into a live operational signal your
            team can act on.
          </motion.p>
          <SignalVisual />
        </div>

        <div className="relative z-10 flex items-center gap-5 text-[10px] font-bold uppercase tracking-[0.16em] text-white/35">
          <span>Encrypted sessions</span>
          <span className="h-1 w-1 rounded-full bg-white/25" />
          <span>Branch-scoped access</span>
          <span className="h-1 w-1 rounded-full bg-white/25" />
          <span>Live events</span>
        </div>
      </section>

      <section className="relative z-10 flex min-h-[100svh] min-w-0 items-center justify-center overflow-y-auto p-5 py-8 sm:p-10 lg:p-10 xl:p-12">
        <motion.div
          className="w-full max-w-[470px]"
          initial={{ opacity: 0, y: 22 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, delay: 0.08, ease }}
        >
          <div className="mb-12 flex items-center gap-3 xl:hidden">
            <span className="grid h-10 w-10 place-items-center rounded-[14px] bg-[var(--brand)] text-sm font-black">
              S
            </span>
            <span className="font-black">StockHub AI</span>
          </div>

          <span className="chip border-[var(--brand)]/20 bg-[var(--brand)]/10 text-[var(--brand-bright)]">
            <Icon name="shield" size={14} />
            Authorized workforce access
          </span>
          <h2 className="display-title mt-7 text-5xl sm:text-6xl">Welcome back.</h2>
          <p className="muted mt-4 max-w-sm text-sm leading-6">
            Enter your company workspace and credentials to open your live operations console.
          </p>

          <form className="mt-9 space-y-5" onSubmit={submit}>
            <label className="block text-xs font-extrabold text-[var(--ink-soft)]">
              Company workspace
              <div className="relative mt-2">
                <Icon
                  name="cube"
                  size={17}
                  className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]"
                />
                <input className="field pl-11" name="tenant" defaultValue="stockhub" required />
              </div>
            </label>

            <label className="block text-xs font-extrabold text-[var(--ink-soft)]">
              Work email
              <div className="relative mt-2">
                <Icon
                  name="user"
                  size={17}
                  className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]"
                />
                <input
                  className="field pl-11"
                  name="email"
                  type="email"
                  autoComplete="username"
                  placeholder="name@company.com"
                  defaultValue="admin@stockhub.example.com"
                  required
                />
              </div>
            </label>

            <label className="block text-xs font-extrabold text-[var(--ink-soft)]">
              Password
              <div className="relative mt-2">
                <Icon
                  name="shield"
                  size={17}
                  className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]"
                />
                <input
                  className="field px-11"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Enter your secure password"
                  required
                />
                <button
                  type="button"
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg px-2 py-1 text-[10px] font-black uppercase tracking-wider text-[var(--ink-muted)] transition-colors hover:text-white"
                  onClick={() => setShowPassword((value) => !value)}
                >
                  {showPassword ? "Hide" : "Show"}
                </button>
              </div>
            </label>

            {error && (
              <motion.p
                role="alert"
                className="rounded-2xl border border-[var(--danger)]/20 bg-[var(--danger)]/10 p-4 text-sm text-[var(--danger)]"
                initial={{ opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
              >
                {error}
              </motion.p>
            )}

            <button
              className="button-primary w-full"
              disabled={pending}
              type="submit"
            >
              {pending ? (
                <>
                  <motion.span
                    className="h-4 w-4 rounded-full border-2 border-white/30 border-t-white"
                    animate={{ rotate: 360 }}
                    transition={{ repeat: Infinity, duration: 0.8, ease: "linear" }}
                  />
                  Securing session…
                </>
              ) : (
                <>
                  Enter operations console
                  <Icon name="arrow" size={17} />
                </>
              )}
            </button>
          </form>

          <p className="muted mt-8 flex items-center justify-center gap-2 text-center text-[11px]">
            <Icon name="shield" size={13} />
            Protected by short-lived sessions and scoped permissions
          </p>
        </motion.div>
      </section>
    </main>
  );
}
