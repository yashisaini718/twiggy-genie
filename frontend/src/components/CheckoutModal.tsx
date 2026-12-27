import { useEffect, useRef, useState } from "react";
import { ShieldCheck, X } from "lucide-react";
import type { OrderPreviewResponse, PlaceOrderResponse } from "../types/api";
import { orderService } from "../services/orderService";

interface CheckoutModalProps {
  token: string | null;
  preview: OrderPreviewResponse | null;
  onClose: () => void;
  onOrderPlaced: (order: PlaceOrderResponse) => void;
}

export function CheckoutModal({
  token,
  preview,
  onClose,
  onOrderPlaced,
}: CheckoutModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (preview && !dialog.open) {
      setError(null);
      dialog.showModal();
    } else if (!preview && dialog.open) {
      dialog.close();
    }
  }, [preview]);

  async function handleApprove() {
    if (!token || !preview) return;
    setSubmitting(true);
    setError(null);
    try {
      const placed = await orderService.placeOrder(
        token,
        preview.confirmation_id,
        true
      );
      onOrderPlaced(placed);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to place order.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="checkout-modal-title"
      onClose={() => {
        if (dialogRef.current) dialogRef.current.returnValue = "";
        onClose();
      }}
    >
      {preview && (
        <div className="dialog-inner">
          <div className="dialog-top">
            <h1 id="checkout-modal-title">Confirm &amp; Place Order</h1>
            <button
              type="button"
              className="btn btn-ghost"
              aria-label="Close confirmation dialog"
              onClick={onClose}
            >
              <X size={18} aria-hidden="true" />
            </button>
          </div>

          <p className="muted" style={{ marginTop: 0 }}>
            <ShieldCheck size={15} style={{ verticalAlign: "text-bottom" }} />{" "}
            Backend-verified order summary. Only your explicit click here places
            the order.
          </p>

          <div
            style={{
              background: "var(--surface-2)",
              borderRadius: "var(--radius-sm)",
              padding: "0.85rem",
              marginBottom: "1rem",
              border: "1px solid var(--border)",
            }}
          >
            <strong>{preview.restaurant.name}</strong>
            <div style={{ marginTop: "0.5rem" }}>
              {preview.items.map((item) => (
                <div
                  key={item.dish_id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "0.88rem",
                    paddingBlock: "0.2rem",
                  }}
                >
                  <span>
                    {item.quantity} × {item.dish_name}
                  </span>
                  <span>₹{Number(item.line_total).toFixed(2)}</span>
                </div>
              ))}
            </div>
            <hr
              style={{
                border: "none",
                borderTop: "1px solid var(--border)",
                marginBlock: "0.55rem",
              }}
            />
            <div style={{ display: "grid", gap: "0.25rem", fontSize: "0.86rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>Subtotal</span>
                <span>₹{Number(preview.subtotal).toFixed(2)}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span>
                  Delivery ({Number(preview.distance_km).toFixed(2)} km ·{" "}
                  {preview.travel_duration_minutes}m)
                </span>
                <span>₹{Number(preview.delivery_fee).toFixed(2)}</span>
              </div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontWeight: 700,
                  fontSize: "0.98rem",
                  paddingTop: "0.25rem",
                }}
              >
                <span>Total</span>
                <span>₹{Number(preview.total_amount).toFixed(2)}</span>
              </div>
            </div>
          </div>

          {error && (
            <p className="banner error" role="alert" style={{ marginBottom: "0.9rem" }}>
              {error}
            </p>
          )}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.6rem" }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={onClose}
              autoFocus
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={submitting}
              onClick={handleApprove}
            >
              {submitting
                ? "Placing order…"
                : `Approve & Pay ₹${Number(preview.total_amount).toFixed(2)}`}
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
