export type BusinessResult = {
  status: string;
  executed: boolean;
  message?: string;
  confirmation_token?: string;
  transaction_id?: string;
  amount_paise?: number;
  description?: string;
  action_type?: string;
  workflow_steps?: string[];
  action?: Record<string, unknown>;
};

export type Product = {
  id: string;
  name: string;
  unit: string;
  stock: number | string;
  price_paise: number;
};

export type Summary = {
  sales_paise: number;
  expenses_paise: number;
  restock_cost_paise: number;
  transactions: number;
  audit_records: number;
};

export type LedgerEntry = {
  id?: string;
  transaction_id?: string;
  entry_type?: string;
  action_type?: string;
  description: string;
  amount_paise: number;
  created_at: string;
};

export async function api<T>(
  path: string,
  body?: unknown
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
    },
    body: body === undefined
      ? undefined
      : JSON.stringify(body),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `Request failed (${response.status})`
    );
  }

  return data as T;
}

export const interpret = (text: string) =>
  api<BusinessResult>("/agent/interpret", { text });

export const confirm = (
  token: string,
  idempotencyKey: string
) =>
  api<BusinessResult>("/actions/confirm", {
    confirmation_token: token,
    idempotency_key: idempotencyKey,
    confirmed: true,
  });

export const cancel = (token: string) =>
  api<BusinessResult>("/actions/cancel", {
    confirmation_token: token,
  });

export const money = (paise: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
  }).format(paise / 100);

