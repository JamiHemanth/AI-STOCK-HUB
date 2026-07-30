"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { FormEvent, useMemo, useState } from "react";
import { Icon } from "@/components/icon";
import { ThemedSelect } from "@/components/themed-select";
import { api, ApiError } from "@/lib/api";
import type { Branch, Product, ProductPage, ProductRequest } from "@/lib/types";

const ease = [0.16, 1, 0.3, 1] as const;

function currency(value: string | number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value));
}

function productFamily(sku: string) {
  const prefix = sku.split("-")[0];
  return (
    {
      PHN: "Smartphone",
      LTP: "Computing",
      TV: "Entertainment",
      AUD: "Audio",
      ACC: "Accessory",
    }[prefix] ?? "Electronics"
  );
}

export default function ProductsPage() {
  const client = useQueryClient();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [directoryBranchId, setDirectoryBranchId] = useState("");
  const [createBranchId, setCreateBranchId] = useState("");
  const [costPrice, setCostPrice] = useState("");
  const [marginPercent, setMarginPercent] = useState("20");
  const [requestProductIds, setRequestProductIds] = useState<Record<string, string>>(
    {},
  );
  const [requestApprovedQuantities, setRequestApprovedQuantities] = useState<
    Record<string, string>
  >({});
  const branches = useQuery({
    queryKey: ["branches"],
    queryFn: () => api<Branch[]>("/branches"),
  });
  const products = useQuery({
    queryKey: ["products", directoryBranchId],
    queryFn: () =>
      api<ProductPage>(
        `/products?limit=100${directoryBranchId ? `&branch_id=${directoryBranchId}` : ""}`,
      ),
  });
  const requests = useQuery({
    queryKey: ["product-requests"],
    queryFn: () => api<ProductRequest[]>("/inventory/product-requests"),
    refetchInterval: 15_000,
  });
  const create = useMutation({
    mutationFn: (payload: object) =>
      api<Product>("/products", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: (product) => {
      setNotice(`${product.name} is now active in the catalog.`);
      void client.invalidateQueries({ queryKey: ["products"] });
    },
  });
  const reviewRequest = useMutation({
    mutationFn: ({
      requestId,
      status,
      productId,
      approvedQuantity,
    }: {
      requestId: string;
      status: "approved" | "rejected";
      productId?: string;
      approvedQuantity?: string;
    }) =>
      api<ProductRequest>(`/inventory/product-requests/${requestId}`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          product_id: productId || null,
          approved_quantity: status === "approved" ? approvedQuantity : null,
          admin_note: null,
        }),
      }),
    onSuccess: (request) => {
      setError("");
      setNotice(
        request.status === "approved"
          ? `${Number(request.approved_quantity).toLocaleString("en-IN")} of ${Number(
              request.quantity,
            ).toLocaleString("en-IN")} requested units of ${
              request.product_name
            } were added only to ${request.branch_name}.`
          : `${request.product_name} was rejected without changing stock.`,
      );
      void client.invalidateQueries({ queryKey: ["product-requests"] });
      void client.invalidateQueries({ queryKey: ["inventory"] });
    },
  });
  const updatePricing = useMutation({
    mutationFn: ({
      productId,
      costPrice: nextCost,
      margin: nextMargin,
    }: {
      productId: string;
      costPrice: string;
      margin: string;
    }) =>
      api<Product>(`/products/${productId}/pricing`, {
        method: "PATCH",
        body: JSON.stringify({
          cost_price: nextCost,
          margin_percent: nextMargin,
        }),
      }),
    onSuccess: (product) => {
      setNotice(`${product.name} pricing and margin were updated.`);
      void client.invalidateQueries({ queryKey: ["products"] });
    },
  });

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return products.data?.items ?? [];
    return (
      products.data?.items.filter(
        (product) =>
          product.name.toLowerCase().includes(query) ||
          product.sku.toLowerCase().includes(query) ||
          product.description?.toLowerCase().includes(query) ||
          product.id.toLowerCase().includes(query),
      ) ?? []
    );
  }, [products.data, search]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    try {
      await create.mutateAsync({
        sku: form.get("sku"),
        name: form.get("name"),
        description: form.get("description") || null,
        cost_price: form.get("cost_price"),
        margin_percent: form.get("margin_percent"),
        tax_rate: form.get("tax"),
        unit: "each",
        identifiers: String(form.get("barcode") ?? "").trim() ? [form.get("barcode")] : [],
        all_branches: !createBranchId,
        branch_ids: createBranchId ? [createBranchId] : [],
        initial_branch_id: createBranchId || null,
        initial_quantity: form.get("initial_quantity") || "0",
      });
      formElement.reset();
      setCostPrice("");
      setMarginPercent("20");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to create product.");
    }
  }

  async function submitPricing(
    event: FormEvent<HTMLFormElement>,
    productId: string,
  ) {
    event.preventDefault();
    setError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    try {
      await updatePricing.mutateAsync({
        productId,
        costPrice: String(form.get("pricing_cost")),
        margin: String(form.get("pricing_margin")),
      });
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "The product margin could not be updated.",
      );
    }
  }

  async function review(
    request: ProductRequest,
    status: "approved" | "rejected",
  ) {
    setError("");
    setNotice("");
    const productId = request.product_id ?? requestProductIds[request.id];
    const approvedQuantity =
      requestApprovedQuantities[request.id] || request.quantity;
    if (status === "approved" && !productId) {
      setError("Select the catalog product before approving this request.");
      return;
    }
    if (
      status === "approved" &&
      (Number(approvedQuantity) <= 0 ||
        Number(approvedQuantity) > Number(request.quantity))
    ) {
      setError("Approved quantity must be greater than zero and cannot exceed the request.");
      return;
    }
    try {
      await reviewRequest.mutateAsync({
        requestId: request.id,
        status,
        productId,
        approvedQuantity,
      });
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "The product request could not be reviewed.",
      );
    }
  }

  const averagePrice =
    (products.data?.items.reduce((sum, product) => sum + Number(product.selling_price), 0) ?? 0) /
    Math.max(products.data?.items.length ?? 0, 1);
  const calculatedPrice =
    Number(costPrice || 0) * (1 + Number(marginPercent || 0) / 100);

  return (
    <>
      <motion.header
        className="page-header"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.55, ease }}
      >
        <div>
          <p className="eyebrow">Electronics catalog</p>
          <h1 className="display-title mt-4 text-5xl sm:text-6xl">Products.</h1>
          <p className="muted mt-4 max-w-xl text-sm leading-6">
            A searchable, scannable product system shared across every authorized branch.
          </p>
        </div>
        <span className="chip">
          <Icon name="package" size={14} className="text-[var(--brand-bright)]" />
          {products.data?.items.length ?? 0} active SKUs
        </span>
      </motion.header>

      <section className="metric-grid metric-grid-3">
        {[
          {
            label: "Active catalog",
            value: String(products.data?.items.length ?? "—"),
            detail: "Electronics products",
          },
          {
            label: "Average price",
            value: products.isPending ? "—" : currency(averagePrice),
            detail: "Across active SKUs",
          },
          {
            label: "Tax profile",
            value: "18%",
            detail: "Standard electronics GST",
          },
        ].map((item, index) => (
          <motion.article
            key={item.label}
            className="surface rounded-3xl p-5"
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.08 + index * 0.05, ease }}
          >
            <p className="muted text-[11px] font-bold">{item.label}</p>
            <p className="mt-2 text-2xl font-black tracking-[-0.04em]">{item.value}</p>
            <p className="muted mt-1 text-[10px]">{item.detail}</p>
          </motion.article>
        ))}
      </section>

      <section className="surface mt-5 overflow-hidden rounded-[1.8rem]">
        <div className="panel-header flex-wrap">
          <div>
            <p className="text-base font-black">Branch product requirements</p>
            <p className="muted mt-1 text-xs">
              Manager requests from every branch, reviewed only by administrators.
            </p>
          </div>
          <span className="chip">{requests.data?.length ?? 0} requests</span>
        </div>
        {(error || notice) && (
          <div
            className={`mx-5 mb-4 rounded-xl border p-3 text-xs ${
              error
                ? "border-[var(--danger)]/20 bg-[var(--danger)]/10 text-[var(--danger)]"
                : "border-[var(--success)]/20 bg-[var(--success)]/10 text-[var(--success)]"
            }`}
          >
            {error || notice}
          </div>
        )}
        <div className="divide-y divide-[var(--line)]">
          {requests.data?.map((request) => (
            <div
              className="grid gap-4 p-5 lg:grid-cols-[1fr_auto] lg:items-center"
              key={request.id}
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-black">{request.product_name}</p>
                  <span className="chip text-[8px]">{request.priority}</span>
                  <span className="chip text-[8px]">{request.status}</span>
                </div>
                <p className="muted mt-2 text-[10px]">
                  {request.branch_name} · Requested by {request.requester_name} · Quantity{" "}
                  {Number(request.quantity).toLocaleString("en-IN")}
                </p>
                {request.approved_quantity && (
                  <p className="mt-1 text-[10px] font-black text-[var(--success)]">
                    Admin supplied{" "}
                    {Number(request.approved_quantity).toLocaleString("en-IN")} of{" "}
                    {Number(request.quantity).toLocaleString("en-IN")} requested
                  </p>
                )}
                <p className="muted mt-1 text-[10px]">{request.reason}</p>
                {!request.product_id && request.status === "requested" && (
                  <div className="mt-3 max-w-md">
                    <ThemedSelect
                      value={requestProductIds[request.id] ?? ""}
                      onValueChange={(productId) =>
                        setRequestProductIds((current) => ({
                          ...current,
                          [request.id]: productId,
                        }))
                      }
                      ariaLabel={`Catalog product for ${request.product_name}`}
                      placeholder="Select the approved catalog product"
                      options={(products.data?.items ?? []).map((product) => ({
                        value: product.id,
                        label: product.name,
                        description: `${product.sku} · ${currency(
                          product.selling_price,
                        )}`,
                      }))}
                    />
                    <p className="muted mt-2 text-[9px]">
                      New requirement: create the product in the catalog, then select it
                      here. Creating a catalog item alone never adds stock.
                    </p>
                  </div>
                )}
                {request.status === "requested" && (
                  <label className="mt-3 block max-w-52 text-[9px] font-black uppercase tracking-wider">
                    Quantity to supply
                    <input
                      className="field mt-2 text-sm"
                      type="number"
                      min="0.000001"
                      max={request.quantity}
                      step="0.000001"
                      value={requestApprovedQuantities[request.id] ?? request.quantity}
                      onChange={(event) =>
                        setRequestApprovedQuantities((current) => ({
                          ...current,
                          [request.id]: event.target.value,
                        }))
                      }
                    />
                  </label>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                {request.status === "requested" && (
                  <>
                    <button
                      className="button-primary min-h-9 px-3 text-[9px]"
                      disabled={
                        reviewRequest.isPending ||
                        (!request.product_id && !requestProductIds[request.id])
                      }
                      onClick={() => void review(request, "approved")}
                    >
                      Approve & send{" "}
                      {Number(
                        requestApprovedQuantities[request.id] ?? request.quantity,
                      ).toLocaleString("en-IN")}
                    </button>
                    <button
                      className="button-secondary min-h-9 px-3 text-[9px]"
                      disabled={reviewRequest.isPending}
                      onClick={() => void review(request, "rejected")}
                    >
                      Reject
                    </button>
                  </>
                )}
                {request.status === "approved" && request.stock_movement_id && (
                  <span className="chip border-emerald-300/20 bg-emerald-300/10 text-[9px] text-emerald-200">
                    <Icon name="check" size={12} /> Stock added once
                  </span>
                )}
              </div>
            </div>
          ))}
          {!requests.isPending && !requests.data?.length && (
            <p className="muted p-8 text-center text-sm">
              Manager product requests will appear here.
            </p>
          )}
        </div>
      </section>

      <div className="content-grid 2xl:grid-cols-[minmax(0,1fr)_390px]">
        <motion.section
          className="surface min-w-0 overflow-hidden rounded-[1.8rem]"
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.16, duration: 0.6, ease }}
        >
          <div className="panel-header flex-wrap">
            <div>
              <p className="text-sm font-black">Product directory</p>
              <p className="muted mt-1 text-[10px]">Pricing and catalog identity</p>
            </div>
            <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
              <ThemedSelect
                className="w-full sm:w-52"
                buttonClassName="min-h-10 py-2 text-xs"
                value={directoryBranchId}
                onValueChange={setDirectoryBranchId}
                ariaLabel="Product directory branch"
                options={[
                  { value: "", label: "All branches", description: "Complete company catalog" },
                  ...(branches.data ?? []).map((branch) => ({
                    value: branch.id,
                    label: branch.name,
                    description: branch.code,
                  })),
                ]}
              />
              <label className="relative w-full sm:w-64">
                <span className="sr-only">Search products</span>
                <Icon
                  name="search"
                  size={16}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]"
                />
                <input
                  className="field min-h-10 py-2 pl-10 text-xs"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search name, ID, SKU, description"
                />
              </label>
            </div>
          </div>

          <div className="product-table-grid hidden gap-4 border-b border-[var(--line)] px-6 py-3 text-[9px] font-black uppercase tracking-[0.16em] text-[var(--ink-muted)] md:grid">
            <span>Product</span>
            <span>SKU</span>
            <span>Tax</span>
            <span className="text-right">Price</span>
          </div>

          <div className="divide-y divide-[var(--line)]">
            {products.isPending &&
              [0, 1, 2, 3].map((item) => (
                <div key={item} className="flex items-center gap-4 px-6 py-5">
                  <div className="skeleton h-11 w-11" />
                  <div className="flex-1">
                    <div className="skeleton h-3 w-1/3" />
                    <div className="skeleton mt-2 h-2.5 w-1/5" />
                  </div>
                </div>
              ))}

            {filtered.map((product, index) => (
              <motion.article
                key={product.id}
                className="product-table-grid data-row grid gap-4 px-5 py-4 md:items-center md:px-6"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: Math.min(index * 0.035, 0.28), ease }}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <span className="product-mark">
                    <Icon name="cube" size={18} />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-extrabold">{product.name}</p>
                    <p className="muted mt-1 line-clamp-2 text-[10px]">
                      {product.description || productFamily(product.sku)}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {product.available_all_branches ? (
                        <span className="chip text-[8px]">All branches</span>
                      ) : (
                        product.branches.map((branch) => (
                          <span className="chip text-[8px]" key={branch.id}>
                            {branch.name}
                          </span>
                        ))
                      )}
                    </div>
                  </div>
                </div>
                <div className="flex items-center justify-between md:block">
                  <span className="muted text-[9px] font-bold uppercase tracking-wider md:hidden">
                    SKU
                  </span>
                  <span className="font-mono text-xs text-[var(--ink-soft)]">{product.sku}</span>
                </div>
                <div className="flex items-center justify-between md:block">
                  <span className="muted text-[9px] font-bold uppercase tracking-wider md:hidden">
                    Tax
                  </span>
                  <span className="text-xs">{Number(product.tax_rate)}%</span>
                </div>
                <div className="flex items-center justify-between md:block md:text-right">
                  <span className="muted text-[9px] font-bold uppercase tracking-wider md:hidden">
                    Price
                  </span>
                  <span className="text-sm font-black">{currency(product.selling_price)}</span>
                  <span className="mt-1 block text-[9px] font-bold text-[var(--success)]">
                    {currency(product.unit_profit ?? 0)} profit · {product.margin_percent ?? 0}%
                  </span>
                </div>
                <details className="rounded-xl border border-[var(--line)] bg-white/[.02] p-3 md:col-span-4">
                  <summary className="cursor-pointer text-[9px] font-black uppercase tracking-wider text-[var(--brand-bright)]">
                    Update admin cost and margin
                  </summary>
                  <form
                    className="mt-3 grid gap-2 sm:grid-cols-[1fr_1fr_auto]"
                    onSubmit={(event) => void submitPricing(event, product.id)}
                  >
                    <input
                      className="field min-h-9 py-2 text-xs"
                      name="pricing_cost"
                      type="number"
                      min="0"
                      step="0.01"
                      defaultValue={product.cost_price ?? product.selling_price}
                      placeholder="Product cost"
                      required
                    />
                    <input
                      className="field min-h-9 py-2 text-xs"
                      name="pricing_margin"
                      type="number"
                      min="0"
                      max="1000"
                      step="0.01"
                      defaultValue={product.margin_percent ?? 0}
                      placeholder="Margin %"
                      required
                    />
                    <button
                      className="button-primary min-h-9 px-4 text-[9px]"
                      disabled={updatePricing.isPending}
                    >
                      Recalculate final price
                    </button>
                  </form>
                </details>
              </motion.article>
            ))}

            {!products.isPending && filtered.length === 0 && (
              <div className="px-6 py-14 text-center">
                <Icon name="search" className="mx-auto text-[var(--ink-muted)]" size={24} />
                <p className="mt-3 text-sm font-black">No products found</p>
                <p className="muted mt-1 text-xs">Try a different name or SKU.</p>
              </div>
            )}
          </div>
        </motion.section>

        <motion.aside
          className="surface-raised rounded-[1.8rem] p-5 sm:p-6 2xl:sticky 2xl:top-24"
          initial={{ opacity: 0, x: 18 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2, duration: 0.6, ease }}
        >
          <div className="flex items-start justify-between">
            <div>
              <p className="eyebrow">Create</p>
              <h2 className="mt-4 text-2xl font-black tracking-[-0.04em]">New product</h2>
            </div>
            <span className="grid h-11 w-11 place-items-center rounded-2xl bg-[var(--brand)]/10 text-[var(--brand-bright)]">
              <Icon name="plus" />
            </span>
          </div>
          <p className="muted mt-3 text-xs leading-5">
            Create the catalog item and optionally add opening inventory to one selected
            branch. Manager requests can be supplied fully or partially.
          </p>

          <form className="mt-6 space-y-4" onSubmit={submit}>
            <label className="block text-[11px] font-extrabold">
              Product availability
              <ThemedSelect
                className="mt-2"
                buttonClassName="text-sm"
                value={createBranchId}
                onValueChange={setCreateBranchId}
                ariaLabel="New product branch availability"
                options={[
                  {
                    value: "",
                    label: "All branches",
                    description: "Available company-wide",
                  },
                  ...(branches.data ?? []).map((branch) => ({
                    value: branch.id,
                    label: branch.name,
                    description: `${branch.code} only`,
                  })),
                ]}
              />
            </label>
            <label className="block text-[11px] font-extrabold">
              Opening inventory quantity
              <input
                className="field mt-2 text-sm"
                name="initial_quantity"
                type="number"
                min="0"
                step="0.000001"
                defaultValue="0"
                disabled={!createBranchId}
              />
              <span className="muted mt-2 block text-[9px] font-medium">
                {createBranchId
                  ? "This quantity is added only to the selected branch."
                  : "Select a particular branch to add opening stock."}
              </span>
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-[11px] font-extrabold">
                SKU
                <input className="field mt-2 text-sm" name="sku" placeholder="PHN-XX-001" required />
              </label>
              <label className="block text-[11px] font-extrabold">
                Barcode
                <input className="field mt-2 text-sm" name="barcode" placeholder="Optional" />
              </label>
            </div>
            <label className="block text-[11px] font-extrabold">
              Product name
              <input
                className="field mt-2 text-sm"
                name="name"
                placeholder="Product display name"
                required
              />
            </label>
            <label className="block text-[11px] font-extrabold">
              Description
              <textarea
                className="field mt-2 min-h-20 resize-none text-sm"
                name="description"
                placeholder="Short catalog description"
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-[11px] font-extrabold">
                Product cost
                <input
                  className="field mt-2 text-sm"
                  name="cost_price"
                  type="number"
                  min="0"
                  step="0.01"
                  placeholder="0.00"
                  value={costPrice}
                  onChange={(event) => setCostPrice(event.target.value)}
                  required
                />
              </label>
              <label className="block text-[11px] font-extrabold">
                Profit margin %
                <input
                  className="field mt-2 text-sm"
                  name="margin_percent"
                  type="number"
                  min="0"
                  max="1000"
                  step="0.01"
                  value={marginPercent}
                  onChange={(event) => setMarginPercent(event.target.value)}
                  required
                />
              </label>
            </div>
            <div className="rounded-2xl border border-[var(--success)]/20 bg-[var(--success)]/[.06] p-4">
              <p className="muted text-[9px] font-black uppercase tracking-wider">
                Final customer price
              </p>
              <p className="mt-2 text-2xl font-black text-[var(--success)]">
                {currency(calculatedPrice)}
              </p>
              <p className="muted mt-1 text-[9px]">
                Includes {currency(Math.max(calculatedPrice - Number(costPrice || 0), 0))} unit
                profit. Cost and margin remain admin-only.
              </p>
            </div>
            <label className="block text-[11px] font-extrabold">
              Tax %
              <input
                className="field mt-2 text-sm"
                name="tax"
                type="number"
                min="0"
                max="100"
                step="0.01"
                defaultValue="18"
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
              <p className="flex items-center gap-2 rounded-xl border border-[var(--success)]/20 bg-[var(--success)]/10 p-3 text-xs text-[var(--success)]">
                <Icon name="check" size={14} />
                {notice}
              </p>
            )}
            <button className="button-primary w-full" disabled={create.isPending}>
              {create.isPending ? "Creating product…" : "Create product"}
              {!create.isPending && <Icon name="arrow" size={16} />}
            </button>
          </form>
        </motion.aside>
      </div>
    </>
  );
}
