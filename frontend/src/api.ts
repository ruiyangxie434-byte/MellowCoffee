export type Role = "customer" | "kitchen" | "admin";
export type Status = "pending" | "preparing" | "ready" | "completed";
export type Amount = string | number;

export interface User {
  id: number;
  username: string;
  role: Role;
  name: string;
}
export interface Profile extends User {
  phone: string;
}
export interface Category {
  id: number;
  name: string;
}
export interface Product {
  id: number;
  category_id?: number;
  category: string;
  name: string;
  description: string;
  price: Amount;
  image_path: string;
  available: boolean | number;
  active?: boolean | number;
  recipe?: { ingredient_id: number; quantity: Amount }[];
}
export interface OrderItem {
  id: number;
  product_id: number;
  product_name: string;
  quantity: number;
  unit_price: Amount;
  subtotal: Amount;
}
export interface Review {
  id: number;
  rating: number;
  comment: string;
  created_at: string;
}
export interface Order {
  id: number;
  order_no: string;
  status: Status;
  customer_id: number;
  customer_name: string;
  total_amount: Amount;
  employee_name: string | null;
  created_at: string;
  started_at: string | null;
  prepared_at: string | null;
  completed_at: string | null;
  items: OrderItem[];
  review: Review | null;
}
export interface Ingredient {
  id: number;
  name: string;
  unit: string;
  stock: Amount;
  low_threshold: Amount;
}
export interface InventoryLog {
  id: number;
  ingredient_name: string;
  unit: string;
  movement_type: "order" | "restock";
  quantity: Amount;
  before_stock: Amount;
  after_stock: Amount;
  order_no: string | null;
  created_at: string;
}
export interface Person {
  id: number;
  name: string;
  username?: string;
  phone?: string;
  active?: boolean | number;
  employee_no?: string;
  gender?: string;
  position?: string;
}
export interface StaffSummary {
  employee_no: string;
  name: string;
  order_count: number;
  avg_minutes: Amount | null;
}
export interface Dashboard {
  kpis: {
    today_orders: number;
    today_revenue: Amount;
    active_orders: number;
    low_stock_count: number;
  };
  trend: { date: string; order_count: number; revenue: Amount }[];
  bestsellers: { product_name: string; quantity: Amount; revenue: Amount }[];
  inventory: Ingredient[];
  staff: StaffSummary[];
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const result = await fetch("/api" + path, {
    method,
    headers:
      body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: "same-origin",
  });
  const payload = await result.json().catch(() => undefined);
  if (!result.ok)
    throw new Error(payload?.error || "服务暂时不可用，请稍后重试。");
  return payload as T;
}

export const currency = (value: Amount) => "¥" + Number(value).toFixed(2);

export const pickupCode = (orderId: number) => String(orderId).padStart(4, "0");

export function dateLabel(value: string | null) {
  if (!value) return "—";
  const parsed = new Date(value.replace(" ", "T"));
  if (Number.isNaN(parsed.valueOf())) return value;
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
}

export function errorText(error: unknown) {
  return error instanceof Error ? error.message : "操作失败，请重试。";
}

export const statuses: Record<Status, string> = {
  pending: "待制作",
  preparing: "制作中",
  ready: "待取餐",
  completed: "已完成",
};
