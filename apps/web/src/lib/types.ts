export type CurrentUser = {
  user_id: string;
  tenant_id: string;
  display_name: string;
  email: string;
  permissions: string[];
  branch_ids: string[];
};

export type Branch = { id: string; code: string; name: string; timezone: string; status: string };
export type Product = {
  id: string;
  sku: string;
  name: string;
  description: string | null;
  category_id: string | null;
  unit: string;
  selling_price: string;
  cost_price: string | null;
  margin_percent: string | null;
  unit_profit: string | null;
  tax_rate: string;
  track_lots: boolean;
  track_expiry: boolean;
    is_active: boolean;
    version: number;
    available_all_branches: boolean;
    branches: { id: string; code: string; name: string }[];
  };
export type ProductPage = { items: Product[]; next_cursor: string | null };
export type Location = { id: string; warehouse_id: string; code: string; name: string; location_type: string };
export type Warehouse = {
  id: string;
  branch_id: string;
  code: string;
  name: string;
  is_default: boolean;
  locations: Location[];
};
export type InventoryBalance = {
  id: string;
  branch_id: string;
  location_id: string;
  product_id: string;
  lot_key: string;
  condition: string;
  on_hand: string;
  reserved: string;
  available: string;
  average_cost: string | null;
  version: number;
};
export type InventoryPage = { items: InventoryBalance[]; next_cursor: string | null };
export type InventorySummary = {
  branch_id: string;
  total_units: string;
  available_units: string;
  inventory_value: string | null;
  stocked_products: number;
  low_stock_lines: number;
};
export type ProductRequest = {
  id: string;
  branch_id: string;
  branch_code: string;
  branch_name: string;
  requested_by: string;
  requester_name: string;
  product_id: string | null;
  product_name: string;
  sku: string | null;
  quantity: string;
  approved_quantity: string | null;
  priority: "low" | "normal" | "high" | "urgent";
  reason: string;
  status: "requested" | "approved" | "rejected" | "fulfilled";
  admin_note: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  stock_movement_id: string | null;
  created_at: string;
  updated_at: string;
};
export type SaleLine = { id: string; product_id: string; location_id: string; product_name: string; sku: string; quantity: string; unit_price: string; tax_amount: string; line_total: string };
export type Sale = { id: string; sale_number: string; branch_id: string; status: string; payment_status: string; payment_reference: string | null; currency: string; subtotal: string; tax_total: string; total: string; version: number; lines: SaleLine[] };

export type Employee = {
  profile_id: string;
  user_id: string;
  branch_id: string;
  branch_code: string;
  branch_name: string;
  email: string;
  display_name: string;
  employee_number: string;
  job_title: string;
  status: string;
  hired_on: string;
  annual_salary: string;
};

export type PerformanceMetric = {
  rank: number;
  user_id: string;
  branch_id: string;
  branch_code: string;
  branch_name: string;
  display_name: string;
  email: string;
  employee_number: string;
  job_title: string;
  revenue: string;
  transactions: number;
  units: string;
  revenue_target: string;
  units_target: string;
  transactions_target: number;
  revenue_attainment: string;
  units_attainment: string;
  transactions_attainment: string;
  overall_attainment: string;
};

export type PerformanceReport = {
  period_start: string;
  period_end: string;
  employees: PerformanceMetric[];
  total_revenue: string;
  total_transactions: number;
  total_units: string;
};

export type CopilotAnswer = {
  conversation_id: string;
  answer: string;
  evidence: { label: string; value: string }[];
  period_start: string;
  period_end: string;
  scope: string;
  deterministic: boolean;
  provider: string;
  branch_count: number;
  workflow: string[];
  suggestions: string[];
};

export type AssistantConversation = {
  id: string;
  branch_id: string | null;
  title: string;
  last_message_at: string;
  created_at: string;
};

export type AssistantConversationDetail = AssistantConversation & {
  messages: {
    id: string;
    role: "user" | "assistant";
    content: string;
    evidence: { label: string; value: string }[];
    provider: string | null;
    created_at: string;
  }[];
};

export type BranchSalesMetric = {
  branch_id: string;
  branch_code: string;
  branch_name: string;
  revenue: string;
  tax: string;
  completed_sales: number;
  draft_sales: number;
  units: string;
  average_sale: string;
  cost_of_goods: string | null;
  gross_profit: string | null;
  gross_margin: string | null;
};

export type BranchSalesReport = {
  period_start: string;
  period_end: string;
  branches: BranchSalesMetric[];
  total_revenue: string;
  total_tax: string;
  total_completed_sales: number;
  total_draft_sales: number;
  total_units: string;
  total_cost_of_goods: string | null;
  total_gross_profit: string | null;
  gross_margin: string | null;
};

export type BranchDetailReport = {
  branch_id: string;
  branch_code: string;
  branch_name: string;
  address: string | null;
  timezone: string;
  period_start: string;
  period_end: string;
  revenue: string;
  net_sales: string;
  tax: string;
  cost_of_goods: string | null;
  gross_profit: string | null;
  gross_margin: string | null;
  completed_sales: number;
  units: string;
  average_sale: string;
  inventory_units: string;
  inventory_value: string | null;
  products: {
    product_id: string;
    sku: string;
    product_name: string;
    units: string;
    net_sales: string;
    tax: string;
    revenue: string;
    cost_of_goods: string | null;
    gross_profit: string | null;
    gross_margin: string | null;
    revenue_share: string;
  }[];
  employees: {
    user_id: string;
    employee_number: string;
    display_name: string;
    job_title: string;
    transactions: number;
    units: string;
    net_sales: string;
    revenue: string;
    cost_of_goods: string | null;
    gross_profit: string | null;
    gross_margin: string | null;
    target_attainment: string;
    rank: number;
  }[];
  inventory: {
    product_id: string;
    sku: string;
    product_name: string;
    on_hand: string;
    available: string;
    average_cost: string | null;
    stock_value: string | null;
    locations: number;
  }[];
  daily_sales: {
    day: string;
    revenue: string;
    profit: string | null;
    transactions: number;
    units: string;
  }[];
};

export type Receipt = {
  sale_id: string;
  receipt_number: string;
  branch_id: string;
  branch_name: string;
  branch_code: string;
  branch_address: string | null;
  employee_name: string;
  employee_email: string;
  currency: string;
  subtotal: string;
  tax_total: string;
  total: string;
  payment_status: string;
  payment_reference: string | null;
  completed_at: string;
  verification_id: string;
  lines: {
    product_id: string;
    product_name: string;
    sku: string;
    quantity: string;
    unit_price: string;
    tax_rate: string;
    tax_amount: string;
    line_total: string;
  }[];
};

export type Customer = {
  id: string;
  branch_id: string;
  customer_number: string;
  name: string;
  email: string | null;
  phone: string | null;
  gstin: string | null;
  address: string | null;
  status: string;
};

export type Invoice = {
  id: string;
  invoice_number: string;
  fiscal_year: string;
  branch_id: string;
  branch_code: string;
  branch_name: string;
  branch_address: string | null;
  sale_id: string;
  sale_number: string;
  customer: Customer | null;
  employee_id: string;
  employee_name: string;
  status: string;
  currency: string;
  subtotal: string;
  tax_total: string;
  total: string;
  refunded_total: string;
  payment_reference: string | null;
  issued_at: string;
  lines: {
    id: string;
    product_id: string;
    product_name: string;
    sku: string;
    quantity: string;
    unit_price: string;
    tax_rate: string;
    tax_amount: string;
    line_total: string;
  }[];
};

export type PaymentRecord = {
  id: string;
  branch_id: string;
  sale_id: string;
  invoice_id: string;
  kind: string;
  amount: string;
  reference: string;
  status: string;
  recorded_at: string;
  reconciled_at: string | null;
};
