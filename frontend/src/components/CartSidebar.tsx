import { useState } from "react";
import { ShoppingBag, Trash2 } from "lucide-react";
import { cartService } from "../services/cartService";
import { orderService } from "../services/orderService";
import type {
  CartResponse,
  OrderPreviewResponse,
  UserProfileResponse,
} from "../types/api";

interface CartSidebarProps {
  token: string | null;
  profile: UserProfileResponse | null;
  cart: CartResponse | null;
  loading: boolean;
  onCartChange: (cart: CartResponse | null) => void;
  onOpenCheckout: (preview: OrderPreviewResponse) => void;
  onRequireAuth: () => void;
  onNotify: (msg: string, kind: "success" | "error") => void;
}

export function CartSidebar({
  token,
  profile,
  cart,
  loading,
  onCartChange,
  onOpenCheckout,
  onRequireAuth,
  onNotify,
}: CartSidebarProps) {
  const [busyId, setBusyId] = useState<number | null>(null);
  const [previewing, setPreviewing] = useState(false);

  async function handleQuantity(itemId: number, nextQty: number) {
    if (!token) return;
    setBusyId(itemId);
    try {
      const updated =
        nextQty <= 0
          ? await cartService.removeItem(token, itemId)
          : await cartService.updateItem(token, itemId, nextQty);
      onCartChange(updated);
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Failed to update cart.",
        "error"
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleClear() {
    if (!token) return;
    try {
      const updated = await cartService.clearCart(token);
      onCartChange(updated);
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Failed to clear cart.",
        "error"
      );
    }
  }

  async function handlePreview() {
    if (!token) {
      onRequireAuth();
      return;
    }
    setPreviewing(true);
    try {
      const preview = await orderService.previewOrder(token);
      onOpenCheckout(preview);
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Unable to preview order.",
        "error"
      );
    } finally {
      setPreviewing(false);
    }
  }

  return (
    <aside className="side-pane" aria-label="Profile summary and active cart">
      <div className="side-section">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <strong>Your Profile</strong>
        </div>
        {!token ? (
          <span className="muted">
            Sign in to sync your diet, allergens, and delivery address.
          </span>
        ) : !profile ? (
          <span className="muted">
            No profile saved yet. Set it up in the Profile tab or ask Genie.
          </span>
        ) : (
          <div style={{ display: "grid", gap: "0.4rem" }}>
            <div className="pill-row">
              <span className="pill accent">{profile.diet}</span>
              <span className="pill">Budget ₹{profile.default_budget}</span>
              {profile.allergens.map((a) => (
                <span key={a} className="pill danger">
                  No {a}
                </span>
              ))}
            </div>
            <span className="muted">
              {profile.city}
              {profile.address ? ` · ${profile.address}` : " · No address"}
            </span>
          </div>
        )}
      </div>

      <div className="side-section" style={{ flex: 1 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <strong>
            <ShoppingBag size={15} style={{ verticalAlign: "text-bottom" }} />{" "}
            Active Cart
          </strong>
          {cart && cart.items.length > 0 && (
            <button
              type="button"
              className="btn btn-ghost"
              style={{ minHeight: "30px", padding: "0.2rem 0.55rem", fontSize: "0.78rem" }}
              onClick={handleClear}
            >
              <Trash2 size={13} aria-hidden="true" /> Clear
            </button>
          )}
        </div>

        {loading ? (
          <div className="skeleton" style={{ height: "72px" }} />
        ) : !cart || cart.items.length === 0 ? (
          <span className="muted">Your cart is empty.</span>
        ) : (
          <>
            {cart.restaurant && (
              <div className="muted">From {cart.restaurant.name}</div>
            )}
            <div>
              {cart.items.map((item) => (
                <div key={item.id} className="cart-item">
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>
                      {item.name}
                    </div>
                    <div className="muted">
                      ₹{Number(item.line_total).toFixed(2)}
                    </div>
                  </div>
                  <div className="qty-stepper">
                    <button
                      type="button"
                      className="qty-btn"
                      aria-label={`Decrease quantity of ${item.name}`}
                      disabled={busyId === item.id}
                      onClick={() => handleQuantity(item.id, item.quantity - 1)}
                    >
                      −
                    </button>
                    <span>{item.quantity}</span>
                    <button
                      type="button"
                      className="qty-btn"
                      aria-label={`Increase quantity of ${item.name}`}
                      disabled={busyId === item.id}
                      onClick={() => handleQuantity(item.id, item.quantity + 1)}
                    >
                      +
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div
              style={{
                marginTop: "auto",
                paddingTop: "0.75rem",
                borderTop: "1px solid var(--border)",
                display: "grid",
                gap: "0.6rem",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
                <span>Subtotal</span>
                <span>₹{Number(cart.subtotal).toFixed(2)}</span>
              </div>
              <button
                type="button"
                className="btn btn-primary"
                disabled={previewing}
                onClick={handlePreview}
              >
                {previewing ? "Calculating…" : "Preview & Checkout"}
              </button>
            </div>
          </>
        )}
      </div>
    </aside>
  );
}
