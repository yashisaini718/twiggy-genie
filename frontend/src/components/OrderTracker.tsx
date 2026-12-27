import { useCallback, useEffect, useState } from "react";
import { FastForward, RefreshCw, XCircle } from "lucide-react";
import { orderService } from "../services/orderService";
import type { OrderTrackingResponse } from "../types/api";

interface OrderTrackerProps {
  token: string | null;
  initialOrderId: number | null;
  onRequireAuth: () => void;
  onNotify: (msg: string, kind: "success" | "error") => void;
}

const STEPS = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];

export function OrderTracker({
  token,
  initialOrderId,
  onRequireAuth,
  onNotify,
}: OrderTrackerProps) {
  const [orderIdInput, setOrderIdInput] = useState(
    initialOrderId ? String(initialOrderId) : ""
  );
  const [order, setOrder] = useState<OrderTrackingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchOrder = useCallback(
    async (idNum: number) => {
      if (!token) {
        onRequireAuth();
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const res = await orderService.trackOrder(token, idNum);
        setOrder(res);
      } catch (err) {
        setOrder(null);
        setError(err instanceof Error ? err.message : "Order not found.");
      } finally {
        setLoading(false);
      }
    },
    [token, onRequireAuth]
  );

  useEffect(() => {
    if (initialOrderId && token) {
      setOrderIdInput(String(initialOrderId));
      fetchOrder(initialOrderId);
    }
  }, [initialOrderId, token, fetchOrder]);

  async function handleCancel() {
    if (!token || !order) return;
    try {
      const res = await orderService.cancelOrder(token, order.order_id);
      onNotify(res.message, "success");
      await fetchOrder(order.order_id);
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Unable to cancel order.",
        "error"
      );
    }
  }

  async function handleSimulateNext() {
    if (!token || !order) return;
    try {
      const res = await orderService.simulateNextStatus(token, order.order_id);
      onNotify(res.message, "success");
      await fetchOrder(order.order_id);
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Unable to advance status.",
        "error"
      );
    }
  }

  const currentIdx = order ? STEPS.indexOf(order.status) : -1;

  return (
    <section className="scroll-pane" aria-label="Order tracking">
      <form
        className="filter-bar"
        onSubmit={(e) => {
          e.preventDefault();
          const parsed = Number(orderIdInput);
          if (parsed > 0) fetchOrder(parsed);
        }}
      >
        <label htmlFor="track-order-id" className="visually-hidden">
          Order ID
        </label>
        <input
          id="track-order-id"
          type="text"
          inputMode="numeric"
          placeholder="Enter Order ID (e.g. 1)"
          value={orderIdInput}
          onChange={(e) => setOrderIdInput(e.target.value)}
        />
        <button type="submit" className="btn btn-primary" disabled={loading}>
          <RefreshCw size={15} aria-hidden="true" />
          {loading ? "Loading…" : "Track order"}
        </button>
      </form>

      {error && (
        <div className="banner error" role="alert">
          {error}
        </div>
      )}

      {!order && !loading && !error && (
        <div className="card">
          <strong>No order selected.</strong>
          <span className="muted">
            Place an order from chat or cart, or enter an existing Order ID
            above.
          </span>
        </div>
      )}

      {order && (
        <article className="card">
          <div className="card-row">
            <div>
              <h3>
                Order #{order.order_id} · {order.restaurant_name}
              </h3>
              <div className="muted">Delivering to: {order.delivery_address}</div>
            </div>
            <span
              className={`pill ${
                order.status === "CANCELLED"
                  ? "danger"
                  : order.status === "DELIVERED"
                    ? "veg"
                    : "accent"
              }`}
            >
              {order.status}
            </span>
          </div>

          {order.status !== "CANCELLED" && (
            <div className="timeline">
              {STEPS.map((step, idx) => (
                <div
                  key={step}
                  className={`step-box ${
                    idx < currentIdx
                      ? "done"
                      : idx === currentIdx
                        ? "current"
                        : ""
                  }`}
                >
                  {step.replaceAll("_", " ")}
                </div>
              ))}
            </div>
          )}

          <div>
            {order.items.map((item) => (
              <div
                key={item.dish_id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontSize: "0.9rem",
                  paddingBlock: "0.2rem",
                }}
              >
                <span>
                  {item.quantity} × {item.dish_name}
                </span>
                <span>₹{Number(item.unit_price).toFixed(2)}</span>
              </div>
            ))}
          </div>

          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              fontWeight: 700,
              paddingTop: "0.5rem",
              borderTop: "1px solid var(--border)",
            }}
          >
            <span>Total (incl. ₹{Number(order.delivery_fee).toFixed(2)} delivery)</span>
            <span>₹{Number(order.total_amount).toFixed(2)}</span>
          </div>

          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => fetchOrder(order.order_id)}
            >
              <RefreshCw size={15} aria-hidden="true" /> Refresh
            </button>
            {["PLACED", "ACCEPTED"].includes(order.status) && (
              <button
                type="button"
                className="btn btn-danger"
                onClick={handleCancel}
              >
                <XCircle size={15} aria-hidden="true" /> Cancel order
              </button>
            )}
            {!["DELIVERED", "CANCELLED"].includes(order.status) && (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={handleSimulateNext}
              >
                <FastForward size={15} aria-hidden="true" /> Simulate next status
              </button>
            )}
          </div>
        </article>
      )}
    </section>
  );
}
