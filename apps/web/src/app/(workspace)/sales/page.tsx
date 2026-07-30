"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";
import { FormEvent, useDeferredValue, useMemo, useState } from "react";
import { Icon } from "@/components/icon";
import { ThemedSelect } from "@/components/themed-select";
import { api, ApiError } from "@/lib/api";
import type { Branch, InventoryPage, Invoice, ProductPage, Sale, Warehouse } from "@/lib/types";

const ease = [0.16, 1, 0.3, 1] as const;

function currency(value: number | string) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(Number(value));
}

export default function SalesPage() {
  const client = useQueryClient();
  const [branchId, setBranchId] = useState("");
  const [productId, setProductId] = useState("");
  const [locationId, setLocationId] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [paymentReference, setPaymentReference] = useState("");
  const [error, setError] = useState("");
  const [productSearch, setProductSearch] = useState("");
  const [cart, setCart] = useState<
    { productId: string; locationId: string; quantity: string }[]
  >([]);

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
  const deferredProductSearch = useDeferredValue(productSearch.trim());
  const productSearchResults = useQuery({
    queryKey: ["products", "search", selectedBranchId, deferredProductSearch],
    queryFn: () =>
      api<ProductPage>(
        `/products?limit=100&branch_id=${selectedBranchId}&query=${encodeURIComponent(deferredProductSearch)}`,
      ),
    enabled: Boolean(selectedBranchId && deferredProductSearch),
  });
  const allLoadedProducts = useMemo(() => {
    const byId = new Map(
      [...(products.data?.items ?? []), ...(productSearchResults.data?.items ?? [])].map(
        (product) => [product.id, product],
      ),
    );
    return [...byId.values()];
  }, [productSearchResults.data, products.data]);
  const selectedProductId = productId || products.data?.items[0]?.id || "";
  const warehouses = useQuery({
    queryKey: ["warehouses", selectedBranchId],
    queryFn: () => api<Warehouse[]>(`/warehouses?branch_id=${selectedBranchId}`),
    enabled: Boolean(selectedBranchId),
  });
  const inventory = useQuery({
    queryKey: ["inventory", selectedBranchId],
    queryFn: () => api<InventoryPage>(`/inventory?branch_id=${selectedBranchId}&limit=100`),
    enabled: Boolean(selectedBranchId),
  });
  const locations = useMemo(
    () => warehouses.data?.flatMap((warehouse) => warehouse.locations) ?? [],
    [warehouses.data],
  );

  const selectedLocationId = locations.some((location) => location.id === locationId)
    ? locationId
    : (locations[0]?.id ?? "");

  const selectedProduct = allLoadedProducts.find(
    (product) => product.id === selectedProductId,
  );
  const visibleProducts = useMemo(() => {
    const query = productSearch.trim().toLowerCase();
    if (!query) return products.data?.items ?? [];
    if (deferredProductSearch === productSearch.trim()) {
      return productSearchResults.data?.items ?? [];
    }
    return (
      allLoadedProducts.filter((product) =>
        [product.name, product.sku, product.id].some((value) =>
          value.toLowerCase().includes(query),
        ),
      ) ?? []
    );
  }, [
    allLoadedProducts,
    deferredProductSearch,
    productSearch,
    productSearchResults.data,
    products.data,
  ]);
  const selectedBalance = inventory.data?.items.find(
    (item) =>
      item.product_id === selectedProductId && item.location_id === selectedLocationId,
  );
  const available = Number(selectedBalance?.available ?? 0);
  const numericQuantity = Math.max(Number(quantity) || 0, 0);
  const cartDetails = cart.map((line) => {
    const product = allLoadedProducts.find((item) => item.id === line.productId);
    const lineSubtotal = Number(product?.selling_price ?? 0) * Number(line.quantity);
    const lineTax = lineSubtotal * (Number(product?.tax_rate ?? 0) / 100);
    return { ...line, product, subtotal: lineSubtotal, tax: lineTax, total: lineSubtotal + lineTax };
  });
  const subtotal = cartDetails.reduce((sum, line) => sum + line.subtotal, 0);
  const tax = cartDetails.reduce((sum, line) => sum + line.tax, 0);
  const total = cartDetails.reduce((sum, line) => sum + line.total, 0);

  function addToBill() {
    if (!selectedProductId || !selectedLocationId || numericQuantity <= 0) return;
    if (numericQuantity > available) {
      setError("The selected quantity is greater than the available stock.");
      return;
    }
    setError("");
    setCart((current) => {
      const existing = current.findIndex(
        (line) =>
          line.productId === selectedProductId && line.locationId === selectedLocationId,
      );
      if (existing < 0) {
        return [
          ...current,
          {
            productId: selectedProductId,
            locationId: selectedLocationId,
            quantity: String(numericQuantity),
          },
        ];
      }
      const next = [...current];
      const combined = Number(next[existing].quantity) + numericQuantity;
      if (combined > available) {
        setError("The combined bill quantity is greater than the available stock.");
        return current;
      }
      next[existing] = { ...next[existing], quantity: String(combined) };
      return next;
    });
    setQuantity("1");
  }

  const sell = useMutation({
    mutationFn: async () => {
      const sale = await api<Sale>("/sales", {
        method: "POST",
        body: JSON.stringify({
          branch_id: selectedBranchId,
          lines: cart.map((line) => ({
            product_id: line.productId,
            location_id: line.locationId,
            quantity: line.quantity,
          })),
        }),
      });
      const completed = await api<Sale>(`/sales/${sale.id}/complete`, {
        method: "POST",
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ payment_reference: paymentReference }),
      });
      const invoice = await api<Invoice>(`/billing/invoices/from-sale/${sale.id}`, {
        method: "POST",
      });
      return { sale: completed, invoice };
    },
    onSuccess: () => {
      setPaymentReference("");
      setQuantity("1");
      setCart([]);
      void client.invalidateQueries({ queryKey: ["inventory"] });
    },
  });

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      await sell.mutateAsync();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Unable to complete the sale.");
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
          <p className="eyebrow">Point of sale</p>
          <h1 className="display-title mt-4 text-5xl sm:text-6xl">Sales.</h1>
          <p className="muted mt-4 max-w-xl text-sm leading-6">
            A focused checkout flow with locked stock validation and immutable sale movements.
          </p>
        </div>
        <label className="w-full text-[10px] font-black uppercase tracking-[0.14em] text-[var(--ink-muted)] sm:w-auto">
          Selling branch
          <ThemedSelect
            className="mt-2 min-w-72"
            buttonClassName="text-sm normal-case tracking-normal"
            value={selectedBranchId}
            onValueChange={(nextBranchId) => {
              setBranchId(nextBranchId);
              setProductId("");
              setLocationId("");
              setCart([]);
            }}
            ariaLabel="Selling branch"
            options={(branches.data ?? []).map((branch) => ({
              value: branch.id,
              label: branch.name,
              description: branch.code,
            }))}
          />
        </label>
      </motion.header>

      <div className="content-grid mt-7 xl:grid-cols-[minmax(0,1fr)_430px]">
        <motion.section
          className="surface overflow-hidden rounded-[1.8rem]"
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.08, duration: 0.6, ease }}
        >
          <div className="panel-header flex-wrap">
            <div>
              <p className="text-sm font-black">Choose a product</p>
              <p className="muted mt-1 text-[10px]">
                Search by product name, SKU, or full/partial product ID
              </p>
            </div>
            <label className="relative w-full sm:w-80">
              <span className="sr-only">Search products by name, SKU, or product ID</span>
              <Icon
                name="search"
                size={16}
                className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[var(--ink-muted)]"
              />
              <input
                className="field min-h-11 py-2 pl-10 text-xs"
                value={productSearch}
                onChange={(event) => setProductSearch(event.target.value)}
                placeholder="Name, SKU, or product ID"
                autoComplete="off"
              />
            </label>
          </div>

          <div className="grid gap-3 p-4 sm:grid-cols-2 sm:p-5 2xl:grid-cols-3">
            {visibleProducts.map((product, index) => {
              const balance = inventory.data?.items.find(
                (item) => item.product_id === product.id,
              );
              const stock =
                inventory.data?.items
                  .filter((item) => item.product_id === product.id)
                  .reduce((sum, item) => sum + Number(item.available), 0) ??
                Number(balance?.available ?? 0);
              const selected = product.id === selectedProductId;
              return (
                <motion.button
                  key={product.id}
                  type="button"
                  className={`group relative overflow-hidden rounded-3xl border p-4 text-left transition-colors ${
                    selected
                      ? "border-[var(--brand)] bg-[var(--brand)]/10"
                      : "border-[var(--line)] bg-white/[.018] hover:border-white/20 hover:bg-white/[.035]"
                  }`}
                  onClick={() => setProductId(product.id)}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.12 + index * 0.035, ease }}
                  whileHover={{ y: -3 }}
                  whileTap={{ scale: 0.985 }}
                >
                  <div className="relative h-28 overflow-hidden rounded-2xl bg-gradient-to-br from-[#41190f] to-[#120e0c]">
                    <div className="absolute -right-8 -top-10 h-32 w-32 rounded-full bg-[var(--brand)]/20 blur-2xl transition-transform duration-500 group-hover:scale-125" />
                    <div className="absolute inset-0 grid place-items-center">
                      <Icon name="cube" size={38} className="text-orange-100/70" />
                    </div>
                    <span
                      className={`absolute right-3 top-3 h-3 w-3 rounded-full border-2 border-[#1a110e] ${
                        stock > 0 ? "bg-[var(--success)]" : "bg-[var(--danger)]"
                      }`}
                    />
                    {selected && (
                      <motion.span
                        className="absolute left-3 top-3 grid h-7 w-7 place-items-center rounded-full bg-[var(--brand)] text-white"
                        initial={{ scale: 0 }}
                        animate={{ scale: 1 }}
                        transition={{ type: "spring", stiffness: 500, damping: 28 }}
                      >
                        <Icon name="check" size={13} />
                      </motion.span>
                    )}
                  </div>
                  <p className="mt-4 line-clamp-1 text-sm font-extrabold">{product.name}</p>
                  <p className="muted mt-1 font-mono text-[9px]">{product.sku}</p>
                  <p className="mt-1 truncate font-mono text-[8px] text-orange-200/50">
                    ID {product.id}
                  </p>
                  <div className="mt-4 flex items-end justify-between">
                    <p className="text-base font-black">{currency(product.selling_price)}</p>
                    <p
                      className={`text-[9px] font-black uppercase tracking-wider ${
                        stock > 0 ? "text-[var(--success)]" : "text-[var(--danger)]"
                      }`}
                    >
                      {stock} available
                    </p>
                  </div>
                </motion.button>
              );
            })}
            {!products.isPending && visibleProducts.length === 0 && (
              <div className="col-span-full rounded-3xl border border-dashed border-[var(--line)] px-6 py-12 text-center">
                <Icon name="search" className="mx-auto text-[var(--ink-muted)]" size={24} />
                <p className="mt-3 text-sm font-black">No matching product</p>
                <p className="muted mt-1 text-xs">
                  Try another product name, SKU, or product ID.
                </p>
              </div>
            )}
          </div>
        </motion.section>

        <motion.aside
          className="surface-raised overflow-hidden rounded-[1.8rem] xl:sticky xl:top-24"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.14, duration: 0.6, ease }}
        >
          <div className="noise relative overflow-hidden border-b border-[var(--line)] bg-gradient-to-br from-[#4e1b0e] to-[#1a100d] p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[10px] font-black uppercase tracking-[0.2em] text-orange-100/50">
                  Checkout
                </p>
                <p className="mt-2 text-xl font-black">Current order</p>
              </div>
              <span className="grid h-11 w-11 place-items-center rounded-2xl bg-white/10">
                <Icon name="sales" />
              </span>
            </div>
          </div>

          <form className="p-6" onSubmit={submit}>
            {selectedProduct ? (
              <div className="flex items-center gap-3 rounded-2xl border border-[var(--line)] bg-white/[.025] p-3">
                <span className="product-mark">
                  <Icon name="cube" size={18} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-extrabold">{selectedProduct.name}</p>
                  <p className="muted mt-1 text-[9px]">{selectedProduct.sku}</p>
                  <p className="mt-1 truncate font-mono text-[8px] text-orange-200/55">
                    ID {selectedProduct.id}
                  </p>
                </div>
                <p className="text-xs font-black">{currency(selectedProduct.selling_price)}</p>
              </div>
            ) : (
              <div className="skeleton h-[70px]" />
            )}

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <label className="block text-[11px] font-extrabold">
                Quantity
                <input
                  className="field mt-2 text-sm"
                  value={quantity}
                  onChange={(event) => setQuantity(event.target.value)}
                  type="number"
                  min="0.000001"
                  max={available || undefined}
                  step="0.000001"
                  required
                />
              </label>
              <label className="block text-[11px] font-extrabold">
                Location
                <ThemedSelect
                  className="mt-2"
                  buttonClassName="text-sm"
                  value={selectedLocationId}
                  onValueChange={setLocationId}
                  ariaLabel="Stock location"
                  options={locations.map((location) => ({
                    value: location.id,
                    label: location.name,
                    description: location.code,
                  }))}
                />
              </label>
            </div>

            <button
              className="button-secondary mt-3 w-full"
              type="button"
              onClick={addToBill}
              disabled={
                !selectedLocationId ||
                !selectedProductId ||
                numericQuantity <= 0 ||
                numericQuantity > available
              }
            >
              <Icon name="plus" size={15} /> Add product to bill
            </button>

            <div className="mt-5 space-y-2">
              <div className="flex items-center justify-between">
                <p className="text-[10px] font-black uppercase tracking-[0.15em] text-[var(--ink-muted)]">
                  Bill items
                </p>
                <span className="chip">{cart.length} products</span>
              </div>
              {cartDetails.map((line) => (
                <motion.div
                  className="rounded-2xl border border-[var(--line)] bg-white/[.025] p-3"
                  key={`${line.productId}-${line.locationId}`}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                >
                  <div className="flex items-start gap-3">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-black">{line.product?.name}</p>
                      <p className="muted mt-1 text-[9px]">
                        {line.product?.sku} · Qty {Number(line.quantity)}
                      </p>
                      <p className="mt-1 truncate font-mono text-[8px] text-orange-200/50">
                        Product ID {line.productId}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs font-black">{currency(line.total)}</p>
                      <button
                        type="button"
                        className="mt-1 text-[9px] font-bold text-[var(--danger)]"
                        onClick={() =>
                          setCart((current) =>
                            current.filter(
                              (item) =>
                                !(
                                  item.productId === line.productId &&
                                  item.locationId === line.locationId
                                ),
                            ),
                          )
                        }
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                </motion.div>
              ))}
              {!cart.length && (
                <p className="muted rounded-2xl border border-dashed border-[var(--line)] p-4 text-center text-[10px]">
                  Select products and add them to this bill.
                </p>
              )}
            </div>

            <label className="mt-4 block text-[11px] font-extrabold">
              Payment reference
              <input
                className="field mt-2 text-sm"
                value={paymentReference}
                onChange={(event) => setPaymentReference(event.target.value)}
                minLength={3}
                placeholder="Cash receipt or provider reference"
                required
              />
            </label>

            <div className="my-6 space-y-3 border-y border-[var(--line)] py-5 text-xs">
              <div className="flex justify-between">
                <span className="muted">Subtotal</span>
                <span className="font-bold">{currency(subtotal)}</span>
              </div>
              <div className="flex justify-between">
                <span className="muted">GST (all bill items)</span>
                <span className="font-bold">{currency(tax)}</span>
              </div>
              <div className="flex items-end justify-between pt-2">
                <span className="font-black">Total</span>
                <span className="text-3xl font-black tracking-[-0.05em]">{currency(total)}</span>
              </div>
            </div>

            <div className="mb-5 flex items-center justify-between rounded-2xl bg-white/[.025] px-4 py-3">
              <span className="muted text-[10px]">Available stock</span>
              <span
                className={`text-xs font-black ${
                  available >= numericQuantity && numericQuantity > 0
                    ? "text-[var(--success)]"
                    : "text-[var(--danger)]"
                }`}
              >
                {available.toLocaleString("en-IN")} units
              </span>
            </div>

            {error && (
              <p
                role="alert"
                className="mb-4 rounded-xl border border-[var(--danger)]/20 bg-[var(--danger)]/10 p-3 text-xs text-[var(--danger)]"
              >
                {error}
              </p>
            )}
            {sell.data && (
              <motion.div
                className="mb-4 rounded-2xl border border-[var(--success)]/20 bg-[var(--success)]/10 p-4"
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
              >
                <div className="flex items-center gap-2 text-[var(--success)]">
                  <Icon name="check" size={16} />
                  <p className="text-xs font-black">Sale completed</p>
                </div>
                <p className="mt-2 font-mono text-[9px] text-[var(--success)]/70">
                  {sell.data.sale.sale_number}
                </p>
                <Link
                  href={`/sales/receipt/${sell.data.sale.id}`}
                  className="mt-3 inline-flex items-center gap-1 text-[10px] font-black text-[var(--success)]"
                >
                  Open printable receipt <Icon name="arrow" size={12} />
                </Link>
                <Link
                  href={`/billing/invoices/${sell.data.invoice.id}`}
                  className="ml-4 mt-3 inline-flex items-center gap-1 text-[10px] font-black text-[var(--success)]"
                >
                  Open GST invoice <Icon name="arrow" size={12} />
                </Link>
              </motion.div>
            )}
            <button
              className="button-primary w-full"
              disabled={
                sell.isPending ||
                cart.length === 0 ||
                !paymentReference ||
                total <= 0
              }
            >
              {sell.isPending ? "Completing secure sale…" : `Charge ${currency(total)}`}
              {!sell.isPending && <Icon name="arrow" size={16} />}
            </button>
            <p className="muted mt-4 flex items-start gap-2 text-[9px] leading-4">
              <Icon name="shield" size={12} className="mt-0.5 shrink-0" />
              Stock is validated under lock before the server commits this sale.
            </p>
          </form>
        </motion.aside>
      </div>
    </>
  );
}
