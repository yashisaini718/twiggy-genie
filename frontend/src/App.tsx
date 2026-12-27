import { useCallback, useEffect, useState } from "react";
import {
  LogIn,
  LogOut,
  MessageSquare,
  Package,
  Store,
  User as UserIcon,
} from "lucide-react";
import { AuthModal } from "./components/AuthModal";
import { CartSidebar } from "./components/CartSidebar";
import { ChatPanel } from "./components/ChatPanel";
import { CheckoutModal } from "./components/CheckoutModal";
import { ExplorePanel } from "./components/ExplorePanel";
import { OrderTracker } from "./components/OrderTracker";
import { ProfilePanel } from "./components/ProfilePanel";
import { ApiError, setUnauthorizedHandler } from "./services/apiClient";
import { cartService } from "./services/cartService";
import { profileService } from "./services/profileService";
import type {
  CartResponse,
  OrderPreviewResponse,
  PlaceOrderResponse,
  UserProfileResponse,
} from "./types/api";

type TabId = "chat" | "explore" | "orders" | "profile";

const TOKEN_KEY = "tg_react_jwt";
const EMAIL_KEY = "tg_react_email";
const CONV_KEY = "tg_react_conv_id";

export function App() {
  const [token, setToken] = useState<string | null>(() =>
    sessionStorage.getItem(TOKEN_KEY)
  );
  const [email, setEmail] = useState<string | null>(() =>
    sessionStorage.getItem(EMAIL_KEY)
  );
  const [conversationId, setConversationId] = useState<string | null>(() =>
    sessionStorage.getItem(CONV_KEY)
  );

  const [tab, setTab] = useState<TabId>("chat");
  const [authOpen, setAuthOpen] = useState(false);
  const [profile, setProfile] = useState<UserProfileResponse | null>(null);
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [loadingSide, setLoadingSide] = useState(false);
  const [pendingPreview, setPendingPreview] =
    useState<OrderPreviewResponse | null>(null);
  const [activeOrderId, setActiveOrderId] = useState<number | null>(null);
  const [toast, setToast] = useState<{
    text: string;
    kind: "success" | "error";
  } | null>(null);

  const notify = useCallback((text: string, kind: "success" | "error") => {
    setToast({ text, kind });
  }, []);

  const handleLogout = useCallback(() => {
    setToken(null);
    setEmail(null);
    setConversationId(null);
    setProfile(null);
    setCart(null);
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(EMAIL_KEY);
    sessionStorage.removeItem(CONV_KEY);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      handleLogout();
      setAuthOpen(true);
      notify("Session expired. Please sign in again.", "error");
    });
    return () => setUnauthorizedHandler(null);
  }, [handleLogout, notify]);

  const refreshUserState = useCallback(async () => {
    if (!token) {
      setProfile(null);
      setCart(null);
      return;
    }
    setLoadingSide(true);
    try {
      const [profRes, cartRes] = await Promise.all([
        profileService.getProfile(token).catch((err) => {
          if (err instanceof ApiError && err.status === 404) return null;
          throw err;
        }),
        cartService.getCart(token),
      ]);
      setProfile(profRes);
      setCart(cartRes);
    } catch (err) {
      if (!(err instanceof ApiError && err.status === 401)) {
        notify(
          err instanceof Error ? err.message : "Failed to load user data.",
          "error"
        );
      }
    } finally {
      setLoadingSide(false);
    }
  }, [token, notify]);

  useEffect(() => {
    refreshUserState();
  }, [refreshUserState]);

  function handleConversationChange(id: string | null) {
    setConversationId(id);
    if (id) {
      sessionStorage.setItem(CONV_KEY, id);
    } else {
      sessionStorage.removeItem(CONV_KEY);
    }
  }

  function handleAuthenticated(newToken: string, userEmail: string) {
    setToken(newToken);
    setEmail(userEmail);
    sessionStorage.setItem(TOKEN_KEY, newToken);
    sessionStorage.setItem(EMAIL_KEY, userEmail);
    notify("Signed in successfully.", "success");
  }

  function handleOrderPlaced(order: PlaceOrderResponse) {
    setPendingPreview(null);
    setActiveOrderId(order.order_id);
    setTab("orders");
    notify(`Order #${order.order_id} placed!`, "success");
    refreshUserState();
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-logo" aria-hidden="true">
            TG
          </div>
          <div>
            <h1>Twiggy Genie</h1>
            <p>AI food-ordering assistant</p>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="Primary navigation">
          <button
            type="button"
            className={`nav-tab ${tab === "chat" ? "active" : ""}`}
            onClick={() => setTab("chat")}
          >
            <MessageSquare size={15} aria-hidden="true" /> Chat
          </button>
          <button
            type="button"
            className={`nav-tab ${tab === "explore" ? "active" : ""}`}
            onClick={() => setTab("explore")}
          >
            <Store size={15} aria-hidden="true" /> Explore
          </button>
          <button
            type="button"
            className={`nav-tab ${tab === "orders" ? "active" : ""}`}
            onClick={() => setTab("orders")}
          >
            <Package size={15} aria-hidden="true" /> Orders
          </button>
          <button
            type="button"
            className={`nav-tab ${tab === "profile" ? "active" : ""}`}
            onClick={() => setTab("profile")}
          >
            <UserIcon size={15} aria-hidden="true" /> Profile
          </button>
        </nav>

        <div className="topbar-actions">
          {token ? (
            <>
              <span className="muted" style={{ fontSize: "0.82rem" }}>
                {email}
              </span>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={handleLogout}
              >
                <LogOut size={15} aria-hidden="true" /> Sign out
              </button>
            </>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setAuthOpen(true)}
            >
              <LogIn size={15} aria-hidden="true" /> Sign in
            </button>
          )}
        </div>
      </header>

      {toast && (
        <div
          className={`banner ${toast.kind}`}
          role="status"
          style={{
            margin: "0.6rem 1.25rem 0",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span>{toast.text}</span>
          <button
            type="button"
            className="btn btn-ghost"
            style={{ minHeight: "28px", padding: "0.1rem 0.5rem" }}
            onClick={() => setToast(null)}
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="main-layout">
        <main className="primary-pane">
          {tab === "chat" && (
            <ChatPanel
              token={token}
              conversationId={conversationId}
              onConversationIdChange={handleConversationChange}
              onRequireAuth={() => setAuthOpen(true)}
              onOpenCheckout={setPendingPreview}
              onRefreshCartAndProfile={refreshUserState}
            />
          )}
          {tab === "explore" && (
            <ExplorePanel
              token={token}
              defaultCity={profile?.city ?? ""}
              onRequireAuth={() => setAuthOpen(true)}
              onCartUpdated={refreshUserState}
              onNotify={notify}
            />
          )}
          {tab === "orders" && (
            <OrderTracker
              token={token}
              initialOrderId={activeOrderId}
              onRequireAuth={() => setAuthOpen(true)}
              onNotify={notify}
            />
          )}
          {tab === "profile" && (
            <ProfilePanel
              token={token}
              profile={profile}
              onProfileSaved={(saved) => setProfile(saved)}
              onRequireAuth={() => setAuthOpen(true)}
              onNotify={notify}
            />
          )}
        </main>

        <CartSidebar
          token={token}
          profile={profile}
          cart={cart}
          loading={loadingSide}
          onCartChange={setCart}
          onOpenCheckout={setPendingPreview}
          onRequireAuth={() => setAuthOpen(true)}
          onNotify={notify}
        />
      </div>

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthenticated={handleAuthenticated}
      />

      <CheckoutModal
        token={token}
        preview={pendingPreview}
        onClose={() => setPendingPreview(null)}
        onOrderPlaced={handleOrderPlaced}
      />
    </div>
  );
}
export default App;
