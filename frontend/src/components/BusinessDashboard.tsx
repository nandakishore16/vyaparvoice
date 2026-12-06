import { useEffect, useState } from "react";
import {
  api,
  money,
  type Product,
  type Summary,
  type LedgerEntry,
} from "../api/business";

function getRows<T>(value: unknown, key: string): T[] {
  if (Array.isArray(value)) return value as T[];

  if (value && typeof value === "object") {
    const rows = (value as Record<string, unknown>)[key];

    if (Array.isArray(rows)) return rows as T[];
  }

  throw new Error(`Unexpected ${key} response.`);
}

export function BusinessDashboard({
  refreshKey,
}: {
  refreshKey: number;
}) {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [ledger, setLedger] = useState<LedgerEntry[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError("");

    Promise.all([
      api<Summary>("/summary"),
      api<unknown>("/products"),
      api<unknown>("/ledger"),
    ])
      .then(([s, p, l]) => {
        if (!active) return;

        setSummary(s);
        setProducts(getRows<Product>(p, "products"));
        setLedger(getRows<LedgerEntry>(l, "ledger"));
      })
      .catch(err => {
        if (active) setError(String(err.message || err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [refreshKey]);

  if (loading) {
    return <p className="text-muted">Loading shop records...</p>;
  }

  if (error) {
    return <p role="alert" className="text-red-700">{error}</p>;
  }

  return (
    <div className="flex flex-col gap-5">
      {summary && (
        <section className="rounded-3xl bg-teal p-5 text-paper">
          <h2 className="text-lg font-semibold">Business overview</h2>
          <p className="text-xs opacity-80">All-time recorded totals</p>

          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4 sm:gap-3">
            {[
              ["Sales", money(summary.sales_paise)],
              ["Expenses", money(summary.expenses_paise)],
              ["Restock costs", money(summary.restock_cost_paise)],
              ["Transactions", summary.transactions],
            ].map(([label, value]) => (
              <div key={label} className="min-w-0 rounded-xl bg-white/10 p-3">
                <p className="text-xs opacity-90">{label}</p>
                <p className="mt-1 text-lg font-bold tabular-nums [overflow-wrap:anywhere] sm:text-xl">{value}</p>
              </div>
            ))}
          </div>

          <p className="mt-3 text-sm">
            Audit records: {summary.audit_records}
          </p>
        </section>
      )}

      <section className="rounded-3xl border border-line bg-paper p-5">
        <h2 className="text-lg font-semibold">Inventory</h2>

        {products.length === 0 && (
          <p className="mt-3 text-muted">No products recorded.</p>
        )}

        {products.map(product => (
          <div
            key={product.id}
            className="grid grid-cols-[minmax(0,1fr)_minmax(0,42%)] gap-3 border-b border-line py-3 [overflow-wrap:anywhere]"
          >
            <div>
              <p className="font-semibold">{product.name}</p>
              <p className="text-xs text-muted">
                {money(product.price_paise)} / {product.unit}
              </p>
            </div>
            <p className="text-right font-semibold text-teal">
              {Number(product.stock)} {product.unit}
            </p>
          </div>
        ))}
      </section>

      <section className="rounded-3xl border border-line bg-paper p-5">
        <h2 className="text-lg font-semibold">Transaction ledger</h2>

        {ledger.length === 0 && (
          <p className="mt-3 text-muted">No confirmed transactions.</p>
        )}

        {ledger.slice(0, 10).map((entry, index) => (
          <div
            key={entry.id || entry.transaction_id || index}
            className="grid grid-cols-[minmax(0,1fr)_minmax(0,42%)] gap-3 border-b border-line py-3 [overflow-wrap:anywhere]"
          >
            <div>
              <p className="font-semibold">{entry.description}</p>
              <p className="text-xs text-muted">
                {entry.entry_type || entry.action_type}
              </p>
              <p className="text-xs text-muted">
                {new Date(entry.created_at).toLocaleString("en-IN")}
              </p>
            </div>
            <p className="text-right font-semibold tabular-nums">
              {money(entry.amount_paise)}
            </p>
          </div>
        ))}
      </section>
    </div>
  );
}

