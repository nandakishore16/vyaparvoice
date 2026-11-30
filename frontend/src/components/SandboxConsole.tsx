import { useEffect, useState, useRef } from "react";
import {
  api,
  confirm,
  cancel,
  money,
  type Product,
  type BusinessResult,
} from "../api/business";

export function SandboxConsole({
  onTransaction,
}: {
  onTransaction: () => void;
}) {
  const [products, setProducts] = useState<Product[]>([]);
  const [kind, setKind] = useState("sale");
  const [product, setProduct] = useState("");
  const [quantity, setQuantity] = useState("");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [result, setResult] = useState<BusinessResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);

  const key = useRef("");

  const pending =
    result?.status === "awaiting_confirmation" &&
    !result.executed;

  useEffect(() => {
    api<Product[]>("/products")
      .then(setProducts)
      .catch(err => setError(err.message));
  }, []);

  async function prepare() {
    setBusy(true);
    setError("");
    setResult(null);
    setUncertain(false);

    try {
      const payload: Record<string, unknown> = {
        action_type: kind,
      };

      if (kind !== "expense") {
        if (!product || !quantity || Number(quantity) <= 0) {
          throw new Error("Select a product and valid quantity.");
        }

        payload.product_name = product;
        payload.quantity = quantity;
      }

      if (kind !== "sale") {
        const value = Number(amount);

        if (!Number.isFinite(value) || value <= 0) {
          throw new Error("Enter a valid amount.");
        }

        if (!/^\d+(\.\d{1,2})?$/.test(amount)) {
          throw new Error("Use at most two decimal places.");
        }

        const [whole, fraction = ""] = amount.split(".");

        payload.amount_paise =
          Number(whole) * 100 +
          Number(fraction.padEnd(2, "0"));
      }

      if (kind === "expense") {
        if (!description.trim()) {
          throw new Error("Enter the expense purpose.");
        }

        payload.description = description.trim();
      }

      key.current = crypto.randomUUID();

      setResult(
        await api<BusinessResult>("/actions/prepare", payload)
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preparation failed.");
    } finally {
      setBusy(false);
    }
  }

  async function finish(approved: boolean) {
    if (!result?.confirmation_token || busy) return;

    setBusy(true);
    setError("");

    try {
      const response = approved
        ? await confirm(result.confirmation_token, key.current)
        : await cancel(result.confirmation_token);

      setResult(response);
      setUncertain(false);
      onTransaction();
    } catch (err) {
      if (approved) setUncertain(true);

      setError(
        err instanceof Error ? err.message : "Request failed."
      );
    } finally {
      setBusy(false);
    }
  }

  const field =
    "w-full rounded-xl border border-line bg-paper p-3";

  return (
    <details className="rounded-3xl border border-line bg-paper p-5">
      <summary className="cursor-pointer font-semibold">
        Manual sandbox / No API keys required
      </summary>

      <p className="mt-3 text-sm text-muted">
        Test the real transaction engine without AI providers.
        This mode uses structured input, not simulated AI.
      </p>

      <fieldset disabled={busy || pending}
        className="mt-4 flex flex-col gap-3">

        <label className="text-sm">Transaction type</label>
        <select className={field} value={kind}
          onChange={e => setKind(e.target.value)}>
          <option value="sale">Sale</option>
          <option value="expense">Expense</option>
          <option value="restock">Restock</option>
        </select>

        {kind !== "expense" && (
          <>
            <label className="text-sm">Product</label>
            <select className={field} value={product}
              onChange={e => setProduct(e.target.value)}>
              <option value="">Select product</option>
              {products.map(p => (
                <option key={p.id} value={p.name}>
                  {p.name} ({p.unit})
                </option>
              ))}
            </select>

            <label className="text-sm">Quantity</label>
            <input className={field} type="number"
              min="0.001" step="0.001" value={quantity}
              onChange={e => setQuantity(e.target.value)} />
          </>
        )}

        {kind !== "sale" && (
          <>
            <label className="text-sm">Total amount (INR)</label>
            <input className={field} type="number"
              min="0.01" step="0.01" value={amount}
              onChange={e => setAmount(e.target.value)} />
          </>
        )}

        {kind === "expense" && (
          <>
            <label className="text-sm">Expense purpose</label>
            <input className={field} value={description}
              onChange={e => setDescription(e.target.value)} />
          </>
        )}

        <button type="button" onClick={prepare}
          className="rounded-xl bg-teal p-3 font-semibold text-paper">
          Prepare transaction
        </button>
      </fieldset>

      {error && (
        <p role="alert" className="mt-3 text-red-700">
          {error}
        </p>
      )}

      {result && (
        <div className="mt-4 rounded-xl border border-line p-3">
          <p>
            {result.executed
              ? "Transaction recorded successfully."
              : result.message || result.status}
          </p>

          {result.executed && result.amount_paise !== undefined && (
            <p className="font-semibold">
              {money(result.amount_paise)}
            </p>
          )}

          {pending && (
            <div className="mt-3 flex gap-3">
              <button disabled={busy || !result.confirmation_token}
                onClick={() => finish(true)}
                className="flex-1 rounded-xl bg-teal p-3 text-paper">
                {uncertain ? "Retry confirmation" : "Confirm"}
              </button>

              <button disabled={busy || uncertain || !result.confirmation_token}
                onClick={() => finish(false)}
                className="flex-1 rounded-xl border border-line p-3">
                Cancel
              </button>
            </div>
          )}
        </div>
      )}
    </details>
  );
}
