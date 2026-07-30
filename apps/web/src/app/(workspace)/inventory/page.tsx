"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { FormEvent, useMemo, useState } from "react";
import { Icon } from "@/components/icon";
import { ThemedSelect } from "@/components/themed-select";
import { api, ApiError } from "@/lib/api";
import type {
  Branch,
  CurrentUser,
  InventoryPage,
  InventorySummary,
  ProductPage,
  ProductRequest,
  Warehouse,
} from "@/lib/types";

const ease = [0.16, 1, 0.3, 1] as const;

function currency(value: number, compact = false) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
    notation: compact ? "compact" : "standard",
  }).format(value);
}

export default function InventoryPageView() {
  const client = useQueryClient();
  const [branchId, setBranchId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const direction = "out" as const;
  const [movementProductId, setMovementProductId] = useState("");
  const [requestProductId, setRequestProductId] = useState("");
  const [requestProductName, setRequestProductName] = useState("");

  const me = useQuery({
    queryKey: ["me"],
    queryFn: () => api<CurrentUser>("/auth/me"),
  });
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const selectedBranchId = branchId || branches.data?.[0]?.id || "";

  const products = useQuery({
    queryKey: ["products", selectedBranchId],
    queryFn: () =>
      api<ProductPage>(`/products?limit=100&branch_id=${selectedBranchId}`),
    enabled: Boolean(selectedBranchId),
  });
  const warehouses = useQuery({
    queryKey: ["warehouses", selectedBranchId],
    queryFn: () => api<Warehouse[]>(`/warehouses?branch_id=${selectedBranchId}`),
    enabled: Boolean(selectedBranchId),
  });
  const locations = useMemo(
    () => warehouses.data?.flatMap((item) => item.locations) ?? [],
    [warehouses.data],
  );
  const inventory = useQuery({
    queryKey: ["inventory", selectedBranchId],
    queryFn: () => api<InventoryPage>(`/inventory?branch_id=${selectedBranchId}&limit=100`),
    enabled: Boolean(selectedBranchId),
    refetchInterval: 10_000,
  });
  const summary = useQuery({
    queryKey: ["inventory", "summary", selectedBranchId],
    queryFn: () =>
      api<InventorySummary>(`/inventory/summary?branch_id=${selectedBranchId}`),
    enabled: Boolean(selectedBranchId),
    refetchInterval: 10_000,
  });
  const adjust = useMutation({
    mutationFn: ({ payload, key }: { payload: object; key: string }) =>
      api("/inventory/adjustments", {
        method: "POST",
        headers: { "Idempotency-Key": key },
        body: JSON.stringify(payload),
      }),
    onSuccess: async () => {
      setNotice("The stock movement was recorded and the balance is synchronized.");
      await client.invalidateQueries({ queryKey: ["inventory"] });
    },
  });
  const isManager =
    (me.data?.permissions.includes("performance.read") ?? false) &&
    !(me.data?.permissions.includes("branches.all") ?? false);
  const isAdmin = me.data?.permissions.includes("branches.all") ?? false;
  const productRequests = useQuery({
    queryKey: ["product-requests", selectedBranchId],
    queryFn: () =>
      api<ProductRequest[]>(
        `/inventory/product-requests?branch_id=${selectedBranchId}`,
      ),
    enabled: Boolean(isManager && selectedBranchId),
    refetchInterval: 15_000,
  });
  const createRequest = useMutation({
    mutationFn: (payload: object) =>
      api<ProductRequest>("/inventory/product-requests", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: async () => {
      setNotice("The product requirement was sent to the administrator.");
      await client.invalidateQueries({ queryKey: ["product-requests"] });
    },
  });
  const outboundProductIds = useMemo(
    () =>
      new Set(
        (inventory.data?.items ?? [])
          .filter((item) => Number(item.available) > 0)
          .map((item) => item.product_id),
      ),
    [inventory.data],
  );
  const movementProducts = useMemo(
    () =>
      (products.data?.items ?? []).filter((product) =>
        outboundProductIds.has(product.id),
      ),
    [outboundProductIds, products.data],
  );
  const movementLocations = useMemo(() => {
    if (!movementProductId) return locations;
    const availability = new Map(
      (inventory.data?.items ?? [])
        .filter(
          (item) =>
            item.product_id === movementProductId && Number(item.available) > 0,
        )
        .map((item) => [item.location_id, Number(item.available)]),
    );
    return locations.filter((location) => availability.has(location.id)).map((location) => ({
      ...location,
      available: availability.get(location.id) ?? 0,
    }));
  }, [inventory.data, locations, movementProductId]);

  const productNames = useMemo(
    () => new Map(products.data?.items.map((item) => [item.id, item.name])),
    [products.data],
  );
  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return inventory.data?.items ?? [];
    return (
      inventory.data?.items.filter((item) =>
        (productNames.get(item.product_id) ?? item.product_id).toLowerCase().includes(query),
      ) ?? []
    );
  }, [inventory.data, productNames, search]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      await adjust.mutateAsync({
        key: crypto.randomUUID(),
        payload: {
          branch_id: selectedBranchId,
          location_id: form.get("location"),
          product_id: form.get("product"),
          direction,
          quantity: form.get("quantity"),
          unit_cost: "0",
          condition: "available",
          lot_key: "",
          reason: form.get("reason"),
        },
      });
      formElement.reset();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to adjust stock.");
    }
  }

  async function submitProductRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setError("");
    setNotice("");
    const selectedProduct = products.data?.items.find(
      (product) => product.id === requestProductId,
    );
    try {
      await createRequest.mutateAsync({
        branch_id: selectedBranchId,
        product_id: requestProductId || null,
        product_name: requestProductName,
        sku: selectedProduct?.sku || String(form.get("requested_sku") || "") || null,
        quantity: form.get("requested_quantity"),
        priority: form.get("priority"),
        reason: form.get("request_reason"),
      });
      formElement.reset();
      setRequestProductId("");
      setRequestProductName("");
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "The product requirement could not be sent.",
      );
    }
  }

  return (
    <>
      <motion.header
        className="page-header"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.55, ease }}
      >
        <div>
          <p className="eyebrow">Stock control</p>
          <h1 className="display-title mt-4 text-5xl sm:text-6xl">Inventory.</h1>
          <p className="muted mt-4 max-w-xl text-sm leading-6">
            Live branch balances backed by immutable, auditable stock movements.
          </p>
        </div>
        <label className="w-full text-[10px] font-black uppercase tracking-[0.14em] text-[var(--ink-muted)] sm:w-auto">
          Active branch
          <ThemedSelect
            className="mt-2 min-w-72"
            buttonClassName="text-sm normal-case tracking-normal"
            value={selectedBranchId}
            onValueChange={(value) => {
              setBranchId(value);
              setMovementProductId("");
            }}
            ariaLabel="Active inventory branch"
            options={(branches.data ?? []).map((item) => ({
              value: item.id,
              label: item.name,
              description: item.code,
            }))}
          />
        </label>
      </motion.header>

      <section className="metric-grid metric-grid-4">
        {[
          {
            icon: "inventory" as const,
            label: "Units on hand",
            value: Number(summary.data?.total_units ?? 0).toLocaleString("en-IN"),
            detail: "Physical stock position",
          },
          {
            icon: "check" as const,
            label: "Available to sell",
            value: Number(summary.data?.available_units ?? 0).toLocaleString("en-IN"),
            detail: "After reservations",
          },
          {
            icon: "activity" as const,
            label: isAdmin ? "Inventory value" : "Stocked products",
            value: isAdmin
              ? currency(Number(summary.data?.inventory_value ?? 0), true)
              : String(summary.data?.stocked_products ?? 0),
            detail: isAdmin
              ? "Admin-only acquisition valuation"
              : "Products currently held by this branch",
          },
          {
            icon: "package" as const,
            label: "Low-stock lines",
            value: String(summary.data?.low_stock_lines ?? 0),
            detail: "Ten or fewer units available",
          },
        ].map((metric, index) => (
          <motion.article
            key={metric.label}
            className="surface rounded-3xl p-5"
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.08 + index * 0.05, ease }}
          >
            <div className="flex items-center justify-between">
              <span className="grid h-9 w-9 place-items-center rounded-xl bg-[var(--brand)]/10 text-[var(--brand-bright)]">
                <Icon name={metric.icon} size={16} />
              </span>
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
            </div>
            <p className="muted mt-5 text-[11px] font-bold">{metric.label}</p>
            <p className="mt-2 text-2xl font-black tracking-[-0.04em]">{metric.value}</p>
            <p className="muted mt-1 text-[10px]">{metric.detail}</p>
          </motion.article>
        ))}
      </section>

      {isManager && (
        <section className="content-grid xl:grid-cols-[.8fr_1.2fr]">
          <article className="surface-raised rounded-[1.8rem] p-6">
            <p className="eyebrow">Branch requirement</p>
            <h2 className="mt-3 text-2xl font-black">Request products from admin.</h2>
            <p className="muted mt-2 text-xs">
              Submit replenishment or new-product requirements. Stock is added only when
              the administrator approves this exact quantity.
            </p>
            <form className="mt-5 space-y-3" onSubmit={submitProductRequest}>
              <label className="block text-[10px] font-bold">
                Existing or new product
                <ThemedSelect
                  className="mt-2"
                  value={requestProductId}
                  onValueChange={(value) => {
                    setRequestProductId(value);
                    const selected = products.data?.items.find(
                      (product) => product.id === value,
                    );
                    setRequestProductName(selected?.name ?? "");
                  }}
                  ariaLabel="Requested product"
                  options={[
                    {
                      value: "",
                      label: "New product requirement",
                      description: "Describe a product not yet in the catalog",
                    },
                    ...(products.data?.items ?? []).map((product) => ({
                      value: product.id,
                      label: product.name,
                      description: `${product.sku} · Final price ${currency(
                        Number(product.selling_price),
                      )}`,
                    })),
                  ]}
                />
              </label>
              <input
                className="field"
                value={requestProductName}
                onChange={(event) => setRequestProductName(event.target.value)}
                placeholder="Required product name"
                minLength={2}
                required
              />
              {!requestProductId && (
                <input
                  className="field"
                  name="requested_sku"
                  placeholder="Suggested SKU (optional)"
                />
              )}
              <div className="grid grid-cols-2 gap-3">
                <input
                  className="field"
                  name="requested_quantity"
                  type="number"
                  min="1"
                  step="1"
                  placeholder="Quantity"
                  required
                />
                <ThemedSelect
                  name="priority"
                  defaultValue="normal"
                  ariaLabel="Request priority"
                  options={[
                    { value: "low", label: "Low" },
                    { value: "normal", label: "Normal" },
                    { value: "high", label: "High" },
                    { value: "urgent", label: "Urgent" },
                  ]}
                />
              </div>
              <textarea
                className="field min-h-20"
                name="request_reason"
                placeholder="Demand, low stock, customer requirement, or other reason"
                minLength={3}
                required
              />
              {error && (
                <p
                  role="alert"
                  className="rounded-xl border border-[var(--danger)]/20 bg-[var(--danger)]/10 p-3 text-xs text-[var(--danger)]"
                >
                  {error}
                </p>
              )}
              {notice && (
                <p className="flex items-start gap-2 rounded-xl border border-[var(--success)]/20 bg-[var(--success)]/10 p-3 text-xs leading-5 text-[var(--success)]">
                  <Icon name="check" size={14} className="mt-0.5 shrink-0" />
                  {notice}
                </p>
              )}
              <button
                className="button-primary w-full"
                disabled={createRequest.isPending || !requestProductName.trim()}
              >
                Send requirement to admin
              </button>
            </form>
          </article>

          <article className="surface overflow-hidden rounded-[1.8rem]">
            <div className="panel-header">
              <div>
                <p className="text-base font-black">Requirement tracker</p>
                <p className="muted mt-1 text-xs">
                  {branches.data?.find((branch) => branch.id === selectedBranchId)?.name}
                </p>
              </div>
              <span className="chip">{productRequests.data?.length ?? 0} requests</span>
            </div>
            <div className="divide-y divide-[var(--line)]">
              {productRequests.data?.map((request) => (
                <div className="p-5" key={request.id}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-black">{request.product_name}</p>
                      <p className="muted mt-1 text-[10px]">
                        Quantity {Number(request.quantity).toLocaleString("en-IN")} ·{" "}
                        {request.priority} priority
                      </p>
                      <p className="muted mt-2 text-[10px]">{request.reason}</p>
                    </div>
                    <span className="chip text-[9px]">{request.status}</span>
                  </div>
                  {request.status === "approved" && request.stock_movement_id && (
                    <p className="mt-3 rounded-xl border border-[var(--success)]/15 bg-[var(--success)]/[.07] p-3 text-[10px] text-[var(--success)]">
                      Approved quantity added to this branch · movement{" "}
                      {request.stock_movement_id.slice(0, 8)}
                    </p>
                  )}
                  {request.admin_note && (
                    <p className="mt-3 rounded-xl bg-white/[.03] p-3 text-[10px]">
                      Admin: {request.admin_note}
                    </p>
                  )}
                </div>
              ))}
              {!productRequests.isPending && !productRequests.data?.length && (
                <p className="muted p-8 text-center text-sm">No requirements submitted yet.</p>
              )}
            </div>
          </article>
        </section>
      )}

      <div
        className={`content-grid ${
          isAdmin ? "2xl:grid-cols-[minmax(0,1fr)_400px]" : ""
        }`}
      >
        <motion.section
          className="surface min-w-0 overflow-hidden rounded-[1.8rem]"
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.16, duration: 0.6, ease }}
        >
          <div className="panel-header flex-wrap">
            <div>
              <p className="text-sm font-black">Live stock position</p>
              <p className="muted mt-1 text-[10px]">
                {inventory.data?.items.length ?? 0} balance dimensions
              </p>
            </div>
            <label className="relative w-full sm:w-64">
              <span className="sr-only">Search inventory</span>
              <Icon
                name="search"
                size={16}
                className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]"
              />
              <input
                className="field min-h-10 py-2 pl-10 text-xs"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search stocked products"
              />
            </label>
          </div>

          <div className="inventory-table-grid hidden gap-4 border-b border-[var(--line)] px-6 py-3 text-[9px] font-black uppercase tracking-[0.16em] text-[var(--ink-muted)] lg:grid">
            <span>Product</span>
            <span>On hand</span>
            <span>Available</span>
            <span>{isAdmin ? "Avg. cost" : "Final price"}</span>
            <span>Status</span>
          </div>

          <div className="divide-y divide-[var(--line)]">
            {inventory.isPending &&
              [0, 1, 2, 3].map((item) => (
                <div key={item} className="flex items-center gap-4 px-6 py-5">
                  <div className="skeleton h-11 w-11" />
                  <div className="flex-1">
                    <div className="skeleton h-3 w-1/3" />
                    <div className="skeleton mt-2 h-2.5 w-1/5" />
                  </div>
                </div>
              ))}

            {filtered.map((item, index) => {
              const available = Number(item.available);
              const healthy = available > 10;
              return (
                <motion.article
                  key={item.id}
                  className="inventory-table-grid data-row grid gap-3 px-5 py-4 lg:items-center lg:gap-4 lg:px-6"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: Math.min(index * 0.03, 0.25), ease }}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="product-mark">
                      <Icon name="cube" size={18} />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-extrabold">
                        {productNames.get(item.product_id) ?? item.product_id.slice(0, 8)}
                      </p>
                      <p className="muted mt-1 text-[10px]">
                        {item.condition} · v{item.version}
                      </p>
                    </div>
                  </div>
                  <div className="flex justify-between text-xs lg:block">
                    <span className="muted lg:hidden">On hand</span>
                    <span className="font-bold">{Number(item.on_hand).toLocaleString("en-IN")}</span>
                  </div>
                  <div className="flex justify-between text-xs lg:block">
                    <span className="muted lg:hidden">Available</span>
                    <span className="font-bold">{available.toLocaleString("en-IN")}</span>
                  </div>
                  <div className="flex justify-between text-xs lg:block">
                    <span className="muted lg:hidden">Average cost</span>
                    <span className="font-bold">
                      {isAdmin
                        ? currency(Number(item.average_cost ?? 0))
                        : currency(
                            Number(
                              products.data?.items.find(
                                (product) => product.id === item.product_id,
                              )?.selling_price ?? 0,
                            ),
                          )}
                    </span>
                  </div>
                  <div className="flex justify-end lg:justify-start">
                    <span
                      className={`rounded-full px-2.5 py-1 text-[9px] font-black uppercase tracking-wider ${
                        healthy
                          ? "bg-[var(--success)]/10 text-[var(--success)]"
                          : "bg-[var(--accent)]/10 text-[var(--accent)]"
                      }`}
                    >
                      {healthy ? "Healthy" : "Low"}
                    </span>
                  </div>
                </motion.article>
              );
            })}

            {!inventory.isPending && filtered.length === 0 && (
              <div className="px-6 py-14 text-center">
                <Icon name="inventory" className="mx-auto text-[var(--ink-muted)]" size={25} />
                <p className="mt-3 text-sm font-black">No stock balances found</p>
                <p className="muted mt-1 text-xs">
                  Approved manager requests will appear here automatically.
                </p>
              </div>
            )}
          </div>
        </motion.section>

        {isAdmin && (
          <motion.aside
          className="surface-raised rounded-[1.8rem] p-5 sm:p-6 2xl:sticky 2xl:top-24"
          initial={{ opacity: 0, x: 18 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2, duration: 0.6, ease }}
        >
          <div className="flex items-start justify-between">
            <div>
              <p className="eyebrow">Movement</p>
              <h2 className="mt-4 text-2xl font-black tracking-[-0.04em]">
                Stock-out correction
              </h2>
            </div>
            <span className="grid h-11 w-11 place-items-center rounded-2xl bg-[var(--brand)]/10 text-[var(--brand-bright)]">
              <Icon name="inventory" />
            </span>
          </div>
          <p className="muted mt-3 text-xs leading-5">
            Inbound stock is locked to approved manager requests. This administrator-only
            form removes stock for verified corrections and creates an immutable movement.
          </p>

          <form className="mt-6 space-y-4" onSubmit={submit}>
            <div className="flex items-center gap-2 rounded-2xl border border-orange-300/15 bg-orange-300/[.06] p-3 text-[10px] text-orange-100/70">
              <Icon name="shield" size={14} />
              Stock in requires a manager request and administrator approval.
            </div>

            <label className="block text-[11px] font-extrabold">
              Product
              <ThemedSelect
                className="mt-2"
                buttonClassName="text-sm"
                name="product"
                value={movementProductId}
                onValueChange={setMovementProductId}
                ariaLabel="Inventory product"
                placeholder="Select stocked product"
                options={movementProducts.map((item) => ({
                  value: item.id,
                  label: item.name,
                  description: `${item.sku} · ${item.id}`,
                }))}
              />
            </label>
            <label className="block text-[11px] font-extrabold">
              Storage location
              <ThemedSelect
                className="mt-2"
                buttonClassName="text-sm"
                name="location"
                key={`${direction}-${movementProductId}-${selectedBranchId}`}
                ariaLabel="Storage location"
                placeholder="Select a location with stock"
                options={movementLocations.map((item) => ({
                  value: item.id,
                  label: item.name,
                  description:
                    "available" in item
                      ? `${item.code} · ${item.available} available`
                      : item.code,
                }))}
              />
            </label>
            <div>
              <label className="block text-[11px] font-extrabold">
                Quantity
                <input
                  className="field mt-2 text-sm"
                  name="quantity"
                  type="number"
                  min="0.000001"
                  step="0.000001"
                  placeholder="0"
                  required
                />
              </label>
            </div>
            <label className="block text-[11px] font-extrabold">
              Business reason
              <textarea
                className="field mt-2 min-h-20 resize-none text-sm"
                name="reason"
                minLength={3}
                placeholder="Receiving, correction, damage, or other reason"
                required
              />
            </label>

            {error && (
              <p
                role="alert"
                className="rounded-xl border border-[var(--danger)]/20 bg-[var(--danger)]/10 p-3 text-xs text-[var(--danger)]"
              >
                {error}
              </p>
            )}
            {notice && (
              <p className="flex items-start gap-2 rounded-xl border border-[var(--success)]/20 bg-[var(--success)]/10 p-3 text-xs leading-5 text-[var(--success)]">
                <Icon name="check" size={14} className="mt-0.5 shrink-0" />
                {notice}
              </p>
            )}
            <button
              className="button-primary w-full"
              disabled={
                adjust.isPending || !movementProductId || !movementLocations.length
              }
            >
              {adjust.isPending ? "Recording movement…" : "Record movement"}
              {!adjust.isPending && <Icon name="arrow" size={16} />}
            </button>
          </form>
          </motion.aside>
        )}
      </div>
    </>
  );
}
