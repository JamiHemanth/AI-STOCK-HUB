"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { Icon } from "@/components/icon";
import { ThemedSelect } from "@/components/themed-select";
import { api, ApiError } from "@/lib/api";
import type {
  Branch,
  CurrentUser,
  Employee,
  Invoice,
  PerformanceReport,
} from "@/lib/types";

function monthPeriod() {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), 1);
  const end = new Date(now.getFullYear(), now.getMonth() + 1, 0);
  const format = (date: Date) =>
    `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(
      date.getDate(),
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

export default function TeamPage() {
  const client = useQueryClient();
  const period = monthPeriod();
  const [selectedEmployee, setSelectedEmployee] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const employees = useQuery({
    queryKey: ["employees"],
    queryFn: () => api<Employee[]>("/workforce/employees"),
  });
  const performance = useQuery({
    queryKey: ["performance", "team", period.start, period.end],
    queryFn: () =>
      api<PerformanceReport>(
        `/workforce/performance?period_start=${period.start}&period_end=${period.end}`,
      ),
  });
  const employeeInvoices = useQuery({
    queryKey: ["invoices", "employee", selectedEmployee],
    queryFn: () =>
      api<Invoice[]>(`/billing/invoices?employee_id=${selectedEmployee}`),
    enabled: Boolean(selectedEmployee),
  });

  const createEmployee = useMutation({
    mutationFn: (payload: Record<string, string>) =>
      api<Employee>("/workforce/employees", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (employee) => {
      setNotice(`${employee.display_name} was securely added to ${employee.branch_name}.`);
      void client.invalidateQueries({ queryKey: ["employees"] });
      void client.invalidateQueries({ queryKey: ["performance"] });
    },
  });
  const saveTarget = useMutation({
    mutationFn: (payload: {
      user_id: string;
      revenue_target: string;
      units_target: string;
      transactions_target: number;
    }) =>
      api("/workforce/targets", {
        method: "PUT",
        body: JSON.stringify({
          ...payload,
          period_start: period.start,
          period_end: period.end,
        }),
      }),
    onSuccess: () => {
      setNotice("The employee target was saved and is now included in performance ranking.");
      void client.invalidateQueries({ queryKey: ["performance"] });
    },
  });
  const updateEmployee = useMutation({
    mutationFn: ({
      userId,
      payload,
    }: {
      userId: string;
      payload: Record<string, string>;
    }) =>
      api<Employee>(`/workforce/employees/${userId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: (employee) => {
      setNotice(`${employee.display_name}'s account and branch assignment were updated.`);
      void client.invalidateQueries({ queryKey: ["employees"] });
      void client.invalidateQueries({ queryKey: ["performance"] });
    },
  });

  async function submitEmployee(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      await createEmployee.mutateAsync({
        branch_id: String(form.get("branch_id")),
        display_name: String(form.get("display_name")),
        email: String(form.get("email")),
        employee_number: String(form.get("employee_number")),
        job_title: String(form.get("job_title")),
        hired_on: String(form.get("hired_on")),
        temporary_password: String(form.get("temporary_password")),
        employee_code: String(form.get("employee_code")),
      });
      formElement.reset();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "The employee could not be created.");
    }
  }

  async function submitTarget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    try {
      await saveTarget.mutateAsync({
        user_id: selectedEmployee || String(form.get("user_id")),
        revenue_target: String(form.get("revenue_target")),
        units_target: String(form.get("units_target")),
        transactions_target: Number(form.get("transactions_target")),
      });
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "The target could not be saved.");
    }
  }

  async function submitEmployeeUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedEmployee) return;
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    try {
      await updateEmployee.mutateAsync({
        userId: selectedEmployee,
        payload: {
          display_name: String(form.get("display_name")),
          job_title: String(form.get("job_title")),
          branch_id: String(form.get("branch_id")),
          status: String(form.get("status")),
          annual_salary: String(form.get("annual_salary")),
        },
      });
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "The employee could not be updated.");
    }
  }

  const managedEmployee = employees.data?.find(
    (employee) => employee.user_id === selectedEmployee,
  );
  const isAdmin = me.data?.permissions.includes("branches.all") ?? false;
  const managedRole = isAdmin ? "manager" : "employee";
  const visiblePerformance =
    performance.data?.employees.filter((metric) =>
      employees.data?.some((employee) => employee.user_id === metric.user_id),
    ) ?? [];
  const employeeBilledTotal =
    employeeInvoices.data?.reduce((sum, invoice) => sum + Number(invoice.total), 0) ?? 0;

  return (
    <>
      <motion.header className="page-header page-header-single" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <p className="eyebrow">People operations</p>
        <h1 className="display-title mt-4 text-5xl sm:text-6xl">Build a high-signal team.</h1>
        <p className="muted mt-4 max-w-2xl text-sm leading-6">
          Create branch-scoped employee accounts, set measurable monthly targets, and rank
          performance using completed sales—not manual scores.
        </p>
      </motion.header>

      {(notice || error) && (
        <div
          className={`mt-6 rounded-2xl border p-4 text-sm ${
            error
              ? "border-[var(--danger)]/20 bg-[var(--danger)]/10 text-[var(--danger)]"
              : "border-[var(--success)]/20 bg-[var(--success)]/10 text-[var(--success)]"
          }`}
        >
          {error || notice}
        </div>
      )}

      <section className="content-grid mt-7 xl:grid-cols-[1.1fr_.9fr]">
        <article className="surface overflow-hidden rounded-[1.8rem]">
          <div className="panel-header">
            <div>
              <p className="text-base font-black">{isAdmin ? "Manager oversight" : "Employee performance"}</p>
              <p className="muted mt-1 text-xs">{period.start} to {period.end}</p>
            </div>
            <span className="chip"><Icon name="team" size={14} /> {employees.data?.length ?? 0} {isAdmin ? "managers" : "employees"}</span>
          </div>
          <div className="divide-y divide-[var(--line)]">
            {visiblePerformance.map((employee, index) => (
              <motion.button
                type="button"
                key={employee.user_id}
                onClick={() => setSelectedEmployee(employee.user_id)}
                className={`ranked-row w-full gap-4 p-5 text-left transition-colors hover:bg-white/[.025] ${
                  selectedEmployee === employee.user_id ? "bg-[var(--brand)]/[.06]" : ""
                }`}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: index * 0.04 }}
              >
                <span className="grid h-11 w-11 place-items-center rounded-2xl bg-[var(--brand)]/10 text-sm font-black text-[var(--brand-bright)]">#{employee.rank}</span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-black">{employee.display_name}</span>
                  <span className="muted mt-1 block text-[10px]">{employee.branch_name} · {employee.employee_number} · {employee.job_title}</span>
                  {isAdmin && (
                    <span className="mt-1 block text-[10px] font-bold text-orange-200/70">
                      Salary{" "}
                      {currency(
                        employees.data?.find(
                          (record) => record.user_id === employee.user_id,
                        )?.annual_salary ?? 0,
                      )}
                    </span>
                  )}
                </span>
                <span className="text-right">
                  <span className="block text-sm font-black">{currency(employee.revenue)}</span>
                  <span className="mt-1 block text-[10px] text-[var(--success)]">{employee.overall_attainment}% of target</span>
                </span>
              </motion.button>
            ))}
          </div>
        </article>

        <div className="space-y-5">
          {managedEmployee && (
            <article className="surface-raised rounded-[1.8rem] p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-black">Manage {managedRole}</p>
                  <p className="muted mt-1 text-[10px]">
                    Updating {managedEmployee.display_name} only. Salary and role changes apply to
                    this selected {managedRole}.
                  </p>
                </div>
                <span className="chip">{managedEmployee.status}</span>
              </div>
              <form
                key={`${managedEmployee.user_id}-${managedEmployee.status}-${managedEmployee.branch_id}-${managedEmployee.annual_salary}`}
                className="mt-5 grid gap-3 sm:grid-cols-2"
                onSubmit={submitEmployeeUpdate}
              >
                <label className="text-[10px] font-bold">
                  Full name
                  <input className="field mt-2" name="display_name" defaultValue={managedEmployee.display_name} required />
                </label>
                <label className="text-[10px] font-bold">
                  Job title
                  <input className="field mt-2" name="job_title" defaultValue={managedEmployee.job_title} required />
                </label>
                <label className="text-[10px] font-bold">
                  Branch
                  <ThemedSelect
                    className="mt-2"
                    name="branch_id"
                    defaultValue={managedEmployee.branch_id}
                    ariaLabel="Employee branch"
                    options={(branches.data ?? []).map((branch) => ({
                      value: branch.id,
                      label: branch.name,
                      description: branch.code,
                    }))}
                  />
                </label>
                <label className="text-[10px] font-bold">
                  Account status
                  <ThemedSelect
                    className="mt-2"
                    name="status"
                    defaultValue={managedEmployee.status}
                    ariaLabel="Employee account status"
                    options={[
                      { value: "active", label: "Active", description: "Can sign in and work" },
                      { value: "suspended", label: "Suspended", description: "Access temporarily blocked" },
                      { value: "archived", label: "Archived", description: "Soft-deleted historical account" },
                    ]}
                  />
                </label>
                <label className="text-[10px] font-bold sm:col-span-2">
                  Annual salary (INR)
                  <input className="field mt-2" name="annual_salary" type="number" min="0" step="0.01" defaultValue={managedEmployee.annual_salary} required />
                </label>
                <button className="button-primary sm:col-span-2" disabled={updateEmployee.isPending}>
                  Save {managedRole} changes
                </button>
              </form>
            </article>
          )}
          <article className="surface-raised rounded-[1.8rem] p-6">
            <div className="flex items-center gap-3">
              <span className="grid h-10 w-10 place-items-center rounded-2xl bg-[var(--brand)]/10 text-[var(--brand-bright)]"><Icon name="target" /></span>
              <div>
                <p className="text-sm font-black">Set {managedRole} monthly target</p>
                <p className="muted mt-1 text-[10px]">Select a direct report from the ranking</p>
              </div>
            </div>
            <form className="mt-5 grid gap-3 sm:grid-cols-3" onSubmit={submitTarget}>
              <input type="hidden" name="user_id" value={selectedEmployee} />
              <label className="text-[10px] font-bold">Revenue<input className="field mt-2" name="revenue_target" type="number" min="0" step="0.01" defaultValue="300000" required /></label>
              <label className="text-[10px] font-bold">Units<input className="field mt-2" name="units_target" type="number" min="0" step="1" defaultValue="20" required /></label>
              <label className="text-[10px] font-bold">Sales<input className="field mt-2" name="transactions_target" type="number" min="0" step="1" defaultValue="8" required /></label>
              <button className="button-primary sm:col-span-3" disabled={!selectedEmployee || saveTarget.isPending}>Save verified target</button>
            </form>
          </article>

          <AnimatePresence mode="wait">
            {managedEmployee && (
              <motion.article
                className="surface overflow-hidden rounded-[1.8rem]"
                key={`bills-${managedEmployee.user_id}`}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
              >
                <div className="panel-header">
                  <div>
                    <p className="text-sm font-black">
                      Bills created by {managedEmployee.display_name}
                    </p>
                    <p className="muted mt-1 text-[10px]">
                      {managedEmployee.branch_name} · Complete verified invoice history
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-lg font-black">{currency(employeeBilledTotal)}</p>
                    <p className="muted mt-1 text-[9px]">
                      {employeeInvoices.data?.length ?? 0} bills
                    </p>
                  </div>
                </div>
                <div className="max-h-[42rem] divide-y divide-[var(--line)] overflow-y-auto">
                  {employeeInvoices.isPending &&
                    [0, 1, 2].map((item) => (
                      <div className="p-5" key={item}>
                        <div className="skeleton h-4 w-1/3" />
                        <div className="skeleton mt-3 h-12 w-full" />
                      </div>
                    ))}
                  {employeeInvoices.data?.map((invoice) => (
                    <div className="p-5" key={invoice.id}>
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <Link
                            className="text-sm font-black transition-colors hover:text-[var(--brand-bright)]"
                            href={`/billing/invoices/${invoice.id}`}
                          >
                            {invoice.invoice_number} →
                          </Link>
                          <p className="muted mt-1 text-[9px]">
                            {new Date(invoice.issued_at).toLocaleString("en-IN")} ·{" "}
                            {invoice.customer?.name ?? "Walk-in customer"}
                          </p>
                          <p className="muted mt-1 text-[9px]">
                            Sale {invoice.sale_number} · Payment {invoice.payment_reference}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className="text-sm font-black">{currency(invoice.total)}</p>
                          <span className="mt-1 inline-flex rounded-full bg-[var(--brand)]/10 px-2 py-1 text-[8px] font-black uppercase text-[var(--brand-bright)]">
                            {invoice.status}
                          </span>
                        </div>
                      </div>
                      <div className="mt-4 space-y-2">
                        {invoice.lines.map((line) => (
                          <div
                            className="grid gap-2 rounded-xl border border-[var(--line)] bg-white/[.02] p-3 text-[9px] sm:grid-cols-[1fr_auto]"
                            key={line.id}
                          >
                            <div className="min-w-0">
                              <p className="truncate font-black">{line.product_name}</p>
                              <p className="muted mt-1">
                                {line.sku} · Qty {Number(line.quantity)} · GST {line.tax_rate}%
                              </p>
                              <p className="mt-1 truncate font-mono text-[8px] text-orange-200/50">
                                Product ID {line.product_id}
                              </p>
                            </div>
                            <p className="font-black">{currency(line.line_total)}</p>
                          </div>
                        ))}
                      </div>
                      <div className="mt-3 flex flex-wrap gap-2">
                        <span className="chip text-[8px]">Subtotal {currency(invoice.subtotal)}</span>
                        <span className="chip text-[8px]">GST {currency(invoice.tax_total)}</span>
                        {Number(invoice.refunded_total) > 0 && (
                          <span className="chip text-[8px] text-[var(--danger)]">
                            Refunded {currency(invoice.refunded_total)}
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                  {!employeeInvoices.isPending && !employeeInvoices.data?.length && (
                    <div className="p-8 text-center">
                      <Icon name="sales" className="mx-auto text-[var(--ink-muted)]" />
                      <p className="mt-3 text-sm font-black">No bills from this employee yet</p>
                      <p className="muted mt-1 text-[10px]">
                        Completed sales will appear here automatically.
                      </p>
                    </div>
                  )}
                </div>
              </motion.article>
            )}
          </AnimatePresence>

          {!isAdmin && <article className="surface rounded-[1.8rem] p-6">
            <p className="text-sm font-black">Create employee account</p>
            <p className="muted mt-1 text-[10px]">Credentials are Argon2-hashed; plaintext is never stored.</p>
            <form className="mt-5 grid gap-3 sm:grid-cols-2" onSubmit={submitEmployee}>
              <label className="text-[10px] font-bold">
                Branch
                <ThemedSelect
                  className="mt-2"
                  name="branch_id"
                  ariaLabel="New employee branch"
                  options={(branches.data ?? []).map((branch) => ({
                    value: branch.id,
                    label: branch.name,
                    description: branch.code,
                  }))}
                />
              </label>
              <label className="text-[10px] font-bold">Full name<input className="field mt-2" name="display_name" minLength={2} required /></label>
              <label className="text-[10px] font-bold">Work email<input className="field mt-2" name="email" type="email" required /></label>
              <label className="text-[10px] font-bold">Employee number<input className="field mt-2" name="employee_number" required /></label>
              <label className="text-[10px] font-bold">Job title<input className="field mt-2" name="job_title" defaultValue="Electronics Sales Associate" required /></label>
              <label className="text-[10px] font-bold">Hired on<input className="field mt-2" name="hired_on" type="date" defaultValue={new Date().toISOString().slice(0, 10)} required /></label>
              <label className="text-[10px] font-bold">Temporary password<input className="field mt-2" name="temporary_password" type="password" minLength={12} autoComplete="new-password" required /></label>
              <label className="text-[10px] font-bold">Employee login code<input className="field mt-2" name="employee_code" type="password" minLength={12} autoComplete="new-password" required /></label>
              <button className="button-primary sm:col-span-2" disabled={createEmployee.isPending}><Icon name="plus" /> Create secured employee</button>
            </form>
          </article>}
        </div>
      </section>
    </>
  );
}
