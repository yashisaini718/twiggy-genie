const TOKEN_KEY = "twiggy_genie_jwt";
const EMAIL_KEY = "twiggy_genie_email";
const CONV_KEY = "twiggy_genie_conversation_id";

const state = {
  token: sessionStorage.getItem(TOKEN_KEY) || "",
  email: sessionStorage.getItem(EMAIL_KEY) || "",
  conversationId: sessionStorage.getItem(CONV_KEY) || null,
  authMode: "login",
  busy: false,
  pendingConfirmation: null,
};

const el = {
  userBadge: document.getElementById("user-badge"),
  newChatBtn: document.getElementById("new-chat-btn"),
  authOpenBtn: document.getElementById("auth-open-btn"),
  logoutBtn: document.getElementById("logout-btn"),
  refreshSidebarBtn: document.getElementById("refresh-sidebar-btn"),
  profileContent: document.getElementById("profile-content"),
  cartContent: document.getElementById("cart-content"),
  cartSubtotal: document.getElementById("cart-subtotal"),
  statusBanner: document.getElementById("status-banner"),
  messages: document.getElementById("messages"),
  welcomeCard: document.getElementById("welcome-card"),
  chatForm: document.getElementById("chat-form"),
  messageInput: document.getElementById("message-input"),
  sendBtn: document.getElementById("send-btn"),
  authDialog: document.getElementById("auth-dialog"),
  authDialogTitle: document.getElementById("auth-dialog-title"),
  authCloseBtn: document.getElementById("auth-close-btn"),
  authForm: document.getElementById("auth-form"),
  authEmail: document.getElementById("auth-email"),
  authPassword: document.getElementById("auth-password"),
  authSubmitBtn: document.getElementById("auth-submit-btn"),
  authError: document.getElementById("auth-error"),
  togglePasswordBtn: document.getElementById("toggle-password-btn"),
  tabLogin: document.getElementById("tab-login"),
  tabSignup: document.getElementById("tab-signup"),
  confirmDialog: document.getElementById("confirm-dialog"),
  confirmCloseBtn: document.getElementById("confirm-close-btn"),
  confirmSummary: document.getElementById("confirm-summary"),
  confirmError: document.getElementById("confirm-error"),
  confirmApproveBtn: document.getElementById("confirm-approve-btn"),
};

function formatCurrency(value) {
  const num = Number(value);
  return Number.isFinite(num) ? `₹${num.toFixed(2)}` : `₹${String(value ?? "0.00")}`;
}

function setBanner(text, kind = "") {
  if (!text) {
    el.statusBanner.hidden = true;
    el.statusBanner.textContent = "";
    el.statusBanner.className = "status-banner";
    return;
  }
  el.statusBanner.textContent = text;
  el.statusBanner.className = kind ? `status-banner ${kind}` : "status-banner";
  el.statusBanner.hidden = false;
}

function authHeaders(extra = {}) {
  return {
    Authorization: `Bearer ${state.token}`,
    ...extra,
  };
}

function saveSession(token, email) {
  state.token = token;
  state.email = email;
  sessionStorage.setItem(TOKEN_KEY, token);
  sessionStorage.setItem(EMAIL_KEY, email);
  syncAuthUI();
}

function clearSession() {
  state.token = "";
  state.email = "";
  state.conversationId = null;
  state.pendingConfirmation = null;
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(EMAIL_KEY);
  sessionStorage.removeItem(CONV_KEY);
  syncAuthUI();
  resetSidebar();
}

function setConversationId(id) {
  state.conversationId = id || null;
  if (state.conversationId) {
    sessionStorage.setItem(CONV_KEY, state.conversationId);
  } else {
    sessionStorage.removeItem(CONV_KEY);
  }
}

function syncAuthUI() {
  const signedIn = Boolean(state.token);
  el.userBadge.hidden = !signedIn;
  el.userBadge.textContent = signedIn ? state.email : "";
  el.newChatBtn.hidden = !signedIn;
  el.logoutBtn.hidden = !signedIn;
  el.refreshSidebarBtn.hidden = !signedIn;
  el.authOpenBtn.hidden = signedIn;
}

function resetSidebar() {
  el.profileContent.className = "panel-body muted";
  el.profileContent.replaceChildren(
    document.createTextNode(
      "Sign in to load your dietary preferences, allergens, and budget."
    )
  );
  el.cartSubtotal.hidden = true;
  el.cartSubtotal.textContent = "";
  el.cartContent.className = "panel-body muted";
  el.cartContent.replaceChildren(document.createTextNode("Your cart is empty."));
}

// ---------- Safe DOM-only inline markdown renderer ----------

function appendInline(parent, text) {
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let lastIndex = 0;
  let match;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      const strong = document.createElement("strong");
      strong.textContent = token.slice(2, -2);
      parent.appendChild(strong);
    } else if (token.startsWith("`") && token.endsWith("`")) {
      const code = document.createElement("code");
      code.textContent = token.slice(1, -1);
      parent.appendChild(code);
    } else if (token.startsWith("*") && token.endsWith("*")) {
      const em = document.createElement("em");
      em.textContent = token.slice(1, -1);
      parent.appendChild(em);
    }
    lastIndex = pattern.lastIndex;
  }
  if (lastIndex < text.length) {
    parent.appendChild(document.createTextNode(text.slice(lastIndex)));
  }
}

function isTableSeparator(line) {
  return /^\|?[\s:-]+\|[\s|:-]+\|?$/.test(line.trim());
}

function splitTableRow(line) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function renderSafeMarkdown(container, rawText) {
  container.replaceChildren();
  const lines = String(rawText || "").replace(/\r\n/g, "\n").split("\n");
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    if (
      trimmed.includes("|") &&
      i + 1 < lines.length &&
      isTableSeparator(lines[i + 1])
    ) {
      const wrap = document.createElement("div");
      wrap.className = "table-wrap";
      const table = document.createElement("table");
      const thead = document.createElement("thead");
      const headerRow = document.createElement("tr");
      for (const cell of splitTableRow(trimmed)) {
        const th = document.createElement("th");
        appendInline(th, cell);
        headerRow.appendChild(th);
      }
      thead.appendChild(headerRow);
      table.appendChild(thead);

      const tbody = document.createElement("tbody");
      i += 2;
      while (i < lines.length && lines[i].trim().includes("|")) {
        const tr = document.createElement("tr");
        for (const cell of splitTableRow(lines[i])) {
          const td = document.createElement("td");
          appendInline(td, cell);
          tr.appendChild(td);
        }
        tbody.appendChild(tr);
        i += 1;
      }
      table.appendChild(tbody);
      wrap.appendChild(table);
      container.appendChild(wrap);
      continue;
    }

    const headingMatch = /^(#{1,4})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      const level = headingMatch[1].length <= 2 ? "h3" : "h4";
      const heading = document.createElement(level);
      appendInline(heading, headingMatch[2]);
      container.appendChild(heading);
      i += 1;
      continue;
    }

    if (/^[-*]\s+/.test(trimmed)) {
      const ul = document.createElement("ul");
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        const li = document.createElement("li");
        appendInline(li, lines[i].trim().replace(/^[-*]\s+/, ""));
        ul.appendChild(li);
        i += 1;
      }
      container.appendChild(ul);
      continue;
    }

    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,4})\s+/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    const p = document.createElement("p");
    appendInline(p, paraLines.join(" "));
    container.appendChild(p);
  }
}

// ---------- Message helpers ----------

function createMessageElement(role, text) {
  if (el.welcomeCard) {
    el.welcomeCard.remove();
  }
  const article = document.createElement("article");
  article.className = `msg msg-${role}`;

  const meta = document.createElement("div");
  meta.className = "msg-meta";
  const label = document.createElement("span");
  label.textContent = role === "user" ? "You" : "Twiggy Genie";
  meta.appendChild(label);

  const tools = document.createElement("span");
  tools.className = "badge-row";
  meta.appendChild(tools);

  const body = document.createElement("div");
  body.className = "msg-body";
  if (role === "user") {
    const p = document.createElement("p");
    p.textContent = text;
    body.appendChild(p);
  } else if (text) {
    renderSafeMarkdown(body, text);
  } else {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "Thinking…";
    body.appendChild(p);
  }

  article.append(meta, body);
  el.messages.appendChild(article);
  el.messages.scrollTop = el.messages.scrollHeight;
  return { article, body, tools };
}

function buildConfirmationSummary(container, preview) {
  container.replaceChildren();

  const restaurant = document.createElement("div");
  const restStrong = document.createElement("strong");
  restStrong.textContent = preview.restaurant?.name || "Restaurant";
  restaurant.appendChild(restStrong);
  container.appendChild(restaurant);

  const list = document.createElement("ul");
  list.className = "cart-list";
  list.style.marginTop = "0.5rem";
  for (const item of preview.items || []) {
    const li = document.createElement("li");
    const left = document.createElement("span");
    left.textContent = `${item.quantity} × ${item.dish_name}`;
    const right = document.createElement("span");
    right.textContent = formatCurrency(item.line_total);
    li.append(left, right);
    list.appendChild(li);
  }
  container.appendChild(list);

  const totals = document.createElement("div");
  totals.className = "confirm-totals";
  const rows = [
    ["Subtotal", formatCurrency(preview.subtotal)],
    ["Delivery fee", formatCurrency(preview.delivery_fee)],
    ["Distance", `${preview.distance_km ?? "—"} km`],
    ["Estimated delivery", `${preview.estimated_delivery_minutes ?? "—"} min`],
  ];
  for (const [label, value] of rows) {
    const row = document.createElement("div");
    row.className = "confirm-row";
    const l = document.createElement("span");
    l.textContent = label;
    const v = document.createElement("span");
    v.textContent = value;
    row.append(l, v);
    totals.appendChild(row);
  }
  const totalRow = document.createElement("div");
  totalRow.className = "confirm-row total";
  const tl = document.createElement("span");
  tl.textContent = "Final total";
  const tv = document.createElement("span");
  tv.textContent = formatCurrency(preview.total_amount);
  totalRow.append(tl, tv);
  totals.appendChild(totalRow);

  container.appendChild(totals);
}

function attachPendingConfirmationCard(article, preview) {
  state.pendingConfirmation = preview;
  const card = document.createElement("div");
  card.className = "order-card";

  const title = document.createElement("strong");
  title.textContent = `Order preview ready · ${formatCurrency(preview.total_amount)}`;
  const hint = document.createElement("span");
  hint.className = "muted";
  hint.textContent = "Confirmation expires 5 minutes after preview.";

  const actions = document.createElement("div");
  actions.className = "order-card-actions";
  const reviewBtn = document.createElement("button");
  reviewBtn.type = "button";
  reviewBtn.className = "btn btn-primary";
  reviewBtn.textContent = "Review & Approve Order";
  reviewBtn.addEventListener("click", () => openConfirmDialog(preview));
  actions.appendChild(reviewBtn);

  card.append(title, hint, actions);
  article.appendChild(card);
  el.messages.scrollTop = el.messages.scrollHeight;
}

function appendOrderStatusCard(order) {
  const { article, body } = createMessageElement("assistant", "");
  body.replaceChildren();
  const card = document.createElement("div");
  card.className = "order-card";

  const title = document.createElement("strong");
  title.textContent = `Order #${order.order_id} · ${order.status}`;
  const info = document.createElement("span");
  info.textContent = `${order.restaurant_name} · Total ${formatCurrency(order.total_amount)}`;

  const actions = document.createElement("div");
  actions.className = "order-card-actions";

  const trackBtn = document.createElement("button");
  trackBtn.type = "button";
  trackBtn.className = "btn btn-secondary";
  trackBtn.textContent = "Refresh status";
  trackBtn.addEventListener("click", async () => {
    const res = await fetch(`/api/orders/${order.order_id}`, {
      headers: authHeaders(),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      title.textContent = `Order #${data.order_id} · ${data.status}`;
      setBanner(`Order #${data.order_id} status: ${data.status}`, "success");
    } else {
      setBanner(data.detail || "Unable to fetch order status.", "error");
    }
  });

  const cancelBtn = document.createElement("button");
  cancelBtn.type = "button";
  cancelBtn.className = "btn btn-danger";
  cancelBtn.textContent = "Cancel order";
  cancelBtn.addEventListener("click", async () => {
    cancelBtn.disabled = true;
    const res = await fetch(`/api/orders/${order.order_id}/cancel`, {
      method: "POST",
      headers: authHeaders(),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      title.textContent = `Order #${data.order_id} · ${data.status}`;
      setBanner(data.message || "Order cancelled.", "success");
    } else {
      cancelBtn.disabled = false;
      setBanner(data.detail || "Unable to cancel order.", "error");
    }
  });

  actions.append(trackBtn, cancelBtn);
  card.append(title, info, actions);
  article.appendChild(card);
  el.messages.scrollTop = el.messages.scrollHeight;
}

// ---------- Profile & Cart Sidebar ----------

async function refreshSidebar() {
  if (!state.token) {
    resetSidebar();
    return;
  }

  try {
    const [profileRes, cartRes] = await Promise.all([
      fetch("/api/users/me/profile", { headers: authHeaders() }),
      fetch("/api/cart", { headers: authHeaders() }),
    ]);

    if (profileRes.status === 401 || cartRes.status === 401) {
      clearSession();
      setBanner("Your session expired. Please sign in again.", "error");
      return;
    }

    if (profileRes.ok) {
      const profile = await profileRes.json();
      const wrap = document.createElement("div");
      wrap.className = "profile-grid";

      const badges = document.createElement("div");
      badges.className = "badge-row";

      const dietPill = document.createElement("span");
      dietPill.className = "pill pill-accent";
      dietPill.textContent = profile.diet;
      badges.appendChild(dietPill);

      const budgetPill = document.createElement("span");
      budgetPill.className = "pill";
      budgetPill.textContent = `Budget ₹${profile.default_budget}`;
      badges.appendChild(budgetPill);

      for (const allergen of profile.allergens || []) {
        const a = document.createElement("span");
        a.className = "pill pill-danger";
        a.textContent = `No ${allergen}`;
        badges.appendChild(a);
      }

      const city = document.createElement("div");
      city.textContent = profile.city || "";
      const addr = document.createElement("div");
      addr.className = "muted";
      addr.textContent = profile.address || "No delivery address saved.";

      wrap.append(badges, city, addr);
      el.profileContent.className = "panel-body";
      el.profileContent.replaceChildren(wrap);
    } else if (profileRes.status === 404) {
      el.profileContent.className = "panel-body muted";
      el.profileContent.replaceChildren(
        document.createTextNode("No profile yet. Ask Genie to set up your profile!")
      );
    }

    if (cartRes.ok) {
      const cart = await cartRes.json();
      const items = cart.items || [];
      if (!items.length) {
        el.cartSubtotal.hidden = true;
        el.cartContent.className = "panel-body muted";
        el.cartContent.replaceChildren(document.createTextNode("Your cart is empty."));
      } else {
        el.cartSubtotal.hidden = false;
        el.cartSubtotal.textContent = formatCurrency(cart.subtotal);
        const wrap = document.createElement("div");
        const rest = document.createElement("strong");
        rest.textContent = cart.restaurant?.name || "";
        const ul = document.createElement("ul");
        ul.className = "cart-list";
        ul.style.marginTop = "0.45rem";
        for (const item of items) {
          const li = document.createElement("li");
          const left = document.createElement("span");
          left.textContent = `${item.quantity} × ${item.name}`;
          const right = document.createElement("span");
          right.textContent = formatCurrency(item.line_total);
          li.append(left, right);
          ul.appendChild(li);
        }
        wrap.append(rest, ul);
        el.cartContent.className = "panel-body";
        el.cartContent.replaceChildren(wrap);
      }
    }
  } catch {
    setBanner("Could not refresh profile and cart.", "error");
  }
}

// ---------- Auth Dialog ----------

function setAuthMode(mode) {
  state.authMode = mode;
  const isLogin = mode === "login";
  el.tabLogin.classList.toggle("active", isLogin);
  el.tabLogin.setAttribute("aria-selected", String(isLogin));
  el.tabSignup.classList.toggle("active", !isLogin);
  el.tabSignup.setAttribute("aria-selected", String(!isLogin));
  el.authDialogTitle.textContent = isLogin
    ? "Sign in to Twiggy Genie"
    : "Create your account";
  el.authSubmitBtn.textContent = isLogin ? "Sign in" : "Create account";
  el.authPassword.setAttribute(
    "autocomplete",
    isLogin ? "current-password" : "new-password"
  );
  el.authError.hidden = true;
}

function openAuthDialog() {
  el.authError.hidden = true;
  if (!el.authDialog.open) {
    el.authDialog.showModal();
  }
}

el.authOpenBtn.addEventListener("click", openAuthDialog);
el.authCloseBtn.addEventListener("click", () => el.authDialog.close());
el.tabLogin.addEventListener("click", () => setAuthMode("login"));
el.tabSignup.addEventListener("click", () => setAuthMode("signup"));

el.togglePasswordBtn.addEventListener("click", () => {
  const showing = el.authPassword.type === "text";
  el.authPassword.type = showing ? "password" : "text";
  el.togglePasswordBtn.setAttribute("aria-pressed", String(!showing));
  el.togglePasswordBtn.setAttribute(
    "aria-label",
    showing ? "Show password" : "Hide password"
  );
  el.togglePasswordBtn.textContent = showing ? "Show" : "Hide";
});

el.authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  el.authError.hidden = true;

  const email = el.authEmail.value.trim();
  const password = el.authPassword.value;
  if (!email || !password) {
    el.authError.textContent = "Please enter your email and password.";
    el.authError.hidden = false;
    return;
  }

  el.authSubmitBtn.disabled = true;
  try {
    if (state.authMode === "signup") {
      const signupRes = await fetch("/api/auth/signup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!signupRes.ok) {
        const err = await signupRes.json().catch(() => ({}));
        throw new Error(err.detail || "Unable to create account.");
      }
    }

    const loginRes = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const loginData = await loginRes.json().catch(() => ({}));
    if (!loginRes.ok || !loginData.access_token) {
      throw new Error(loginData.detail || "Incorrect email or password.");
    }

    saveSession(loginData.access_token, email);
    el.authForm.reset();
    el.authDialog.close();
    setBanner("Signed in successfully.", "success");
    await refreshSidebar();
  } catch (err) {
    el.authError.textContent = err.message || "Authentication failed.";
    el.authError.hidden = false;
  } finally {
    el.authSubmitBtn.disabled = false;
  }
});

el.logoutBtn.addEventListener("click", () => {
  clearSession();
  setBanner("Signed out.");
});

el.newChatBtn.addEventListener("click", () => {
  setConversationId(null);
  el.messages.replaceChildren();
  const card = document.createElement("article");
  card.className = "welcome-card";
  card.id = "welcome-card";
  const h2 = document.createElement("h2");
  h2.textContent = "New conversation started";
  const p = document.createElement("p");
  p.textContent = "Ask me for restaurants, menus, cart updates, or order status.";
  card.append(h2, p);
  el.messages.appendChild(card);
  el.welcomeCard = card;
  setBanner("");
});

el.refreshSidebarBtn.addEventListener("click", refreshSidebar);

// ---------- Order Confirmation Dialog ----------

function openConfirmDialog(preview) {
  state.pendingConfirmation = preview;
  el.confirmError.hidden = true;
  el.confirmApproveBtn.disabled = false;
  el.confirmApproveBtn.textContent = `Approve & Place Order · ${formatCurrency(
    preview.total_amount
  )}`;
  buildConfirmationSummary(el.confirmSummary, preview);
  if (!el.confirmDialog.open) {
    el.confirmDialog.showModal();
  }
}

el.confirmCloseBtn.addEventListener("click", () => el.confirmDialog.close());
el.confirmDialog.addEventListener("close", () => {
  el.confirmDialog.returnValue = "";
});

el.confirmApproveBtn.addEventListener("click", async () => {
  const preview = state.pendingConfirmation;
  if (!preview?.confirmation_id) return;

  el.confirmApproveBtn.disabled = true;
  el.confirmError.hidden = true;
  try {
    const res = await fetch("/api/orders/place", {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        confirmation_id: preview.confirmation_id,
        approved: true,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || "Could not place order.");
    }
    state.pendingConfirmation = null;
    el.confirmDialog.close();
    setBanner(`Order #${data.order_id} placed successfully!`, "success");
    appendOrderStatusCard(data);
    await refreshSidebar();
  } catch (err) {
    el.confirmError.textContent = err.message || "Order placement failed.";
    el.confirmError.hidden = false;
    el.confirmApproveBtn.disabled = false;
  }
});

// ---------- SSE Streaming Chat ----------

async function sendMessage(text) {
  if (!state.token) {
    openAuthDialog();
    return;
  }
  const message = text.trim();
  if (!message || state.busy) return;

  state.busy = true;
  el.sendBtn.disabled = true;
  setBanner("");
  createMessageElement("user", message);
  const assistant = createMessageElement("assistant", "");

  let streamedText = "";
  let shouldRefreshSidebar = false;
  const activeTools = new Set();

  const renderToolBadges = () => {
    assistant.tools.replaceChildren();
    for (const name of activeTools) {
      const badge = document.createElement("span");
      badge.className = "pill";
      badge.textContent = `Running ${name}…`;
      assistant.tools.appendChild(badge);
    }
  };

  try {
    const response = await fetch("/api/chat/stream", {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        message,
        conversation_id: state.conversationId,
      }),
    });

    if (response.status === 401) {
      clearSession();
      openAuthDialog();
      throw new Error("Please sign in again.");
    }

    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || `Request failed (${response.status}).`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";

      for (const frame of frames) {
        let eventName = "message";
        let dataLine = "";
        for (const line of frame.split("\n")) {
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLine += line.slice(5).trim();
          }
        }
        if (!dataLine) continue;
        const payload = JSON.parse(dataLine);

        if (eventName === "meta" && payload.conversation_id) {
          setConversationId(payload.conversation_id);
        } else if (eventName === "tool_start") {
          activeTools.add(payload.tool);
          if (
            [
              "add_to_cart",
              "clear_cart",
              "update_my_profile",
              "preview_order",
              "cancel_order",
            ].includes(payload.tool)
          ) {
            shouldRefreshSidebar = true;
          }
          renderToolBadges();
        } else if (eventName === "tool_end") {
          activeTools.delete(payload.tool);
          renderToolBadges();
        } else if (eventName === "token" && payload.text) {
          streamedText += payload.text;
          renderSafeMarkdown(assistant.body, streamedText);
          el.messages.scrollTop = el.messages.scrollHeight;
        } else if (eventName === "done") {
          if (payload.conversation_id) {
            setConversationId(payload.conversation_id);
          }
          const finalText = payload.reply || streamedText;
          renderSafeMarkdown(assistant.body, finalText);
          if (payload.pending_confirmation) {
            attachPendingConfirmationCard(
              assistant.article,
              payload.pending_confirmation
            );
            openConfirmDialog(payload.pending_confirmation);
          }
        } else if (eventName === "error") {
          throw new Error(payload.detail || "Assistant error.");
        }
      }
    }

    if (shouldRefreshSidebar) {
      await refreshSidebar();
    }
  } catch (err) {
    const p = document.createElement("p");
    p.style.color = "var(--danger)";
    p.textContent = err.message || "Something went wrong.";
    assistant.body.replaceChildren(p);
    setBanner(err.message || "Request failed.", "error");
  } finally {
    activeTools.clear();
    renderToolBadges();
    state.busy = false;
    el.sendBtn.disabled = false;
    el.messageInput.focus();
  }
}

el.chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const value = el.messageInput.value;
  el.messageInput.value = "";
  await sendMessage(value);
});

el.messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    el.chatForm.requestSubmit();
  }
});

for (const chip of document.querySelectorAll(".chip[data-prompt]")) {
  chip.addEventListener("click", () => {
    const prompt = chip.getAttribute("data-prompt") || "";
    if (!state.token) {
      openAuthDialog();
      return;
    }
    sendMessage(prompt);
  });
}

// Initial bootstrap
syncAuthUI();
if (state.token) {
  refreshSidebar();
}
