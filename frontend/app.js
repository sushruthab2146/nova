const state = {
  token: sessionStorage.getItem("novabank_token") || null,
  user: null,
  balanceHidden: false,
  currentBalance: 0,
  txFilter: "ALL",
  qrObjectUrl: null,
};

const DEMO_ACCOUNTS = [
  { name: "Rahul Sharma", email: "rahul@demo.com", password: "password123" },
  { name: "Priya Patel", email: "priya@demo.com", password: "password123" },
  { name: "Arjun Kumar", email: "arjun@demo.com", password: "password123" },
];

const $ = (id) => document.getElementById(id);

let toastTimer = null;
function showToast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
}

function formatINR(val) {
  return `₹${Number(val || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = String(text ?? "");
  return div.innerHTML;
}

async function apiFetch(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(path, { ...options, headers });
  if (res.status === 401 && state.token && !path.startsWith("/auth/")) {
    logoutLocal("Session expired. Please log in again.");
    throw new Error("Unauthorized");
  }
  return res;
}

async function parseError(res, fallback) {
  try {
    const data = await res.json();
    if (Array.isArray(data.detail)) {
      return data.detail.map((d) => d.msg || "Invalid input").join("; ");
    }
    return data.detail || fallback;
  } catch {
    return fallback;
  }
}

function showView(viewId) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  $(viewId).classList.add("active");
}

function switchTab(tabId) {
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
  $(tabId).classList.add("active");

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabId);
  });

  if (tabId === "tab-history") {
    loadAllTransactions();
  } else if (tabId === "tab-receive" && !state.qrObjectUrl) {
    loadQrCode();
  }
}

function openModal({ title, bodyHtml, buttons = [] }) {
  $("modal-title").textContent = title;
  $("modal-body").innerHTML = bodyHtml;
  const footer = $("modal-footer");
  footer.innerHTML = "";
  buttons.forEach((b) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `btn ${b.className || "btn-ghost"}`;
    btn.textContent = b.label;
    btn.addEventListener("click", b.onClick);
    footer.appendChild(btn);
  });
  $("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  $("modal-backdrop").classList.add("hidden");
}

// ─── AUTH ───────────────────────────────────────────────────
async function handleLogin(e) {
  e.preventDefault();
  const email = $("login-email").value.trim();
  const password = $("login-password").value;

  const res = await apiFetch("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) {
    showToast(await parseError(res, "Login failed."));
    return;
  }

  const data = await res.json();
  state.token = data.access_token;
  state.user = data.user;
  sessionStorage.setItem("novabank_token", state.token);

  showToast("Login successful!");
  await initDashboard();
  showView("view-main");
  switchTab("tab-home");
}

async function handleRegister(e) {
  e.preventDefault();
  const fullName = $("reg-name").value.trim();
  const email = $("reg-email").value.trim();
  const phone = $("reg-phone").value.trim();
  const password = $("reg-password").value;
  const confirm = $("reg-confirm-password").value;
  const customUpiSuffix = $("reg-upi-suffix").value.trim().toLowerCase();

  if (password !== confirm) {
    showToast("Passwords do not match.");
    return;
  }

  const payload = { full_name: fullName, email, phone, password };
  if (customUpiSuffix) payload.custom_upi_suffix = customUpiSuffix;

  const res = await apiFetch("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    showToast(await parseError(res, "Registration failed."));
    return;
  }

  const created = await res.json();
  $("register-form").reset();
  $("login-email").value = created.email;
  $("login-password").value = "";
  showToast(`Account created! UPI ID: ${created.upi_id}`);
  showView("view-login");
}

function showDemoAccountsModal() {
  const buttonsHtml = DEMO_ACCOUNTS.map(
    (acc) => `
    <button type="button" class="demo-btn" data-email="${escapeHtml(acc.email)}">
      <strong>${escapeHtml(acc.name)}</strong><br />
      <span class="muted">${escapeHtml(acc.email)}</span>
    </button>
  `
  ).join("");

  openModal({
    title: "Select Demo Account",
    bodyHtml: `<div class="demo-list">${buttonsHtml}</div>`,
    buttons: [{ label: "Close", onClick: closeModal }],
  });

  document.querySelectorAll(".demo-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const match = DEMO_ACCOUNTS.find((a) => a.email === btn.dataset.email);
      if (match) {
        $("login-email").value = match.email;
        $("login-password").value = match.password;
      }
      closeModal();
    });
  });
}

function logoutLocal(message = "Logged out successfully.") {
  state.token = null;
  state.user = null;
  if (state.qrObjectUrl) {
    URL.revokeObjectURL(state.qrObjectUrl);
    state.qrObjectUrl = null;
  }
  sessionStorage.removeItem("novabank_token");
  showView("view-login");
  showToast(message);
}

// ─── DASHBOARD & PROFILE ────────────────────────────────────
async function initDashboard() {
  if (!state.user) {
    const res = await apiFetch("/users/me");
    if (!res.ok) {
      logoutLocal("Please log in to continue.");
      return;
    }
    state.user = await res.json();
  }
  renderUserDetails();
  await refreshHomeData();
  await loadQrCode();
}

function renderUserDetails() {
  const u = state.user;
  if (!u) return;

  state.currentBalance = u.balance;
  $("home-greeting").textContent = `Hello, ${u.full_name}`;
  $("home-acc-num").textContent = `Acc: ${u.account_number}`;
  $("home-upi-id").textContent = u.upi_id;
  updateBalanceDisplay();

  $("receive-upi-text").textContent = `UPI ID: ${u.upi_id}`;
  $("receive-acc-text").textContent = `Account No: ${u.account_number}`;
  $("receive-ifsc-text").textContent = `IFSC Code: ${u.ifsc_code}`;

  $("profile-avatar").textContent = (u.full_name || "U")[0].toUpperCase();
  $("profile-name").textContent = u.full_name;
  $("profile-email").textContent = u.email;
  $("profile-phone").textContent = u.phone;
  $("profile-upi").textContent = `UPI: ${u.upi_id}`;
  $("profile-bank").textContent = `Acc: ${u.account_number} | IFSC: ${u.ifsc_code}`;
}

function updateBalanceDisplay() {
  $("home-balance").textContent = state.balanceHidden
    ? "₹ • • • • • •"
    : formatINR(state.currentBalance);
}

async function refreshHomeData() {
  const [balRes, txRes] = await Promise.all([
    apiFetch("/account/balance"),
    apiFetch("/transactions"),
  ]);

  if (balRes.ok) {
    const b = await balRes.json();
    state.currentBalance = b.balance;
    if (state.user) {
      state.user.balance = b.balance;
      state.user.upi_id = b.upi_id;
    }
    updateBalanceDisplay();
  }

  if (txRes.ok) {
    const txs = await txRes.json();
    renderTxList($("recent-tx-list"), txs.slice(0, 5));
    renderTxList($("all-tx-list"), txs);
  }
}

async function loadAllTransactions() {
  const query = $("tx-search-input").value.trim();
  const params = new URLSearchParams();
  if (query) params.set("query", query);
  if (state.txFilter && state.txFilter !== "ALL") params.set("type", state.txFilter);

  const qs = params.toString();
  const res = await apiFetch(`/transactions${qs ? `?${qs}` : ""}`);
  if (res.ok) {
    const txs = await res.json();
    renderTxList($("all-tx-list"), txs);
  }
}

function renderTxList(container, transactions) {
  if (!transactions || transactions.length === 0) {
    container.innerHTML = `<div class="empty-state">No transactions found.</div>`;
    return;
  }

  const userId = state.user ? state.user.id : null;
  container.innerHTML = "";

  transactions.forEach((tx) => {
    let isCredit = false;
    let subtitle = tx.transaction_id;
    if (tx.transaction_type === "DEPOSIT") {
      isCredit = true;
      subtitle = `Demo Deposit • ${tx.transaction_id}`;
    } else if (tx.transaction_type === "WITHDRAW") {
      isCredit = false;
      subtitle = `Demo Withdrawal • ${tx.transaction_id}`;
    } else if (tx.receiver_id === userId) {
      isCredit = true;
      subtitle = `Received from ${tx.sender_name || "User"} • ${tx.transaction_id}`;
    } else {
      isCredit = false;
      subtitle = `Sent to ${tx.receiver_name || "User"} • ${tx.transaction_id}`;
    }

    const row = document.createElement("button");
    row.type = "button";
    row.className = "tx-item";
    row.innerHTML = `
      <span class="tx-badge ${isCredit ? "credit" : "debit"}">${isCredit ? "↙" : "↗"}</span>
      <div class="tx-main">
        <div class="tx-title">${escapeHtml(tx.description || "Banking Transaction")}</div>
        <div class="tx-sub">${escapeHtml(subtitle)}</div>
      </div>
      <div class="tx-amt ${isCredit ? "credit" : "debit"}">${isCredit ? "+" : "-"}${formatINR(tx.amount)}</div>
    `;
    row.addEventListener("click", () => showTxDetailModal(tx));
    container.appendChild(row);
  });
}

function showTxDetailModal(tx) {
  const dt = new Date(tx.created_at).toLocaleString();
  const rows = [
    ["Transaction ID", tx.transaction_id],
    ...(tx.upi_ref ? [["UPI Ref No.", tx.upi_ref]] : []),
    ["Type", tx.transaction_type],
    ["Amount", formatINR(tx.amount)],
    ["Status", tx.status],
    ...(tx.sender_upi ? [["From UPI", `${tx.sender_name || ""} (${tx.sender_upi})`]] : []),
    ...(tx.receiver_upi ? [["To UPI", `${tx.receiver_name || ""} (${tx.receiver_upi})`]] : []),
    ["Description", tx.description || "N/A"],
    ["Date", dt],
  ];

  const html = `<div class="receipt-rows">${rows
    .map(
      ([k, v]) => `<div class="receipt-row"><span>${escapeHtml(k)}</span><span>${escapeHtml(v)}</span></div>`
    )
    .join("")}</div>`;

  openModal({
    title: "Transaction Receipt",
    bodyHtml: html,
    buttons: [
      { label: "Close", onClick: closeModal },
      {
        label: "Download PDF",
        className: "btn-primary",
        onClick: () => downloadReceiptPdf(tx.transaction_id),
      },
    ],
  });
}

async function downloadReceiptPdf(transactionId) {
  const res = await apiFetch(`/transactions/${encodeURIComponent(transactionId)}/pdf`);
  if (!res.ok) {
    showToast("Failed to download PDF receipt.");
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `Receipt_${transactionId}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  showToast(`Downloaded Receipt_${transactionId}.pdf`);
}

// ─── DEPOSIT & WITHDRAW ─────────────────────────────────────
function showAmountModal({ title, buttonText, className, onConfirm }) {
  openModal({
    title,
    bodyHtml: `
      <label class="field">
        <span>Amount (₹)</span>
        <input type="number" id="modal-amt-input" step="0.01" min="0.01" placeholder="500" />
      </label>
      <div class="preset-chips">
        <button type="button" class="chip" data-preset="500">+₹500</button>
        <button type="button" class="chip" data-preset="1000">+₹1,000</button>
        <button type="button" class="chip" data-preset="5000">+₹5,000</button>
      </div>
    `,
    buttons: [
      { label: "Cancel", onClick: closeModal },
      {
        label: buttonText,
        className,
        onClick: async () => {
          const val = parseFloat($("modal-amt-input").value);
          if (!val || val <= 0) {
            showToast("Enter an amount greater than ₹0.");
            return;
          }
          closeModal();
          await onConfirm(val);
        },
      },
    ],
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("modal-amt-input").value = btn.dataset.preset;
    });
  });
}

async function executeDeposit(amount) {
  const res = await apiFetch("/transactions/deposit", {
    method: "POST",
    body: JSON.stringify({ amount }),
  });
  if (!res.ok) {
    showToast(await parseError(res, "Deposit failed."));
    return;
  }
  showToast(`Deposited ${formatINR(amount)}`);
  await refreshHomeData();
}

async function executeWithdraw(amount) {
  const res = await apiFetch("/transactions/withdraw", {
    method: "POST",
    body: JSON.stringify({ amount }),
  });
  if (!res.ok) {
    showToast(await parseError(res, "Withdrawal failed."));
    return;
  }
  showToast(`Withdrew ${formatINR(amount)}`);
  await refreshHomeData();
}

// ─── SEND & UPI PAY ─────────────────────────────────────────
async function checkUpiLive() {
  const val = $("send-receiver").value.trim().toLowerCase();
  const statusEl = $("upi-check-status");
  statusEl.className = "status-line";

  if (!val) {
    statusEl.textContent = "";
    return;
  }
  if (!val.includes("@")) {
    statusEl.textContent = "Not a UPI ID — will look up by email, phone, or account no.";
    return;
  }

  const res = await apiFetch(`/transactions/upi/validate?upi_id=${encodeURIComponent(val)}`);
  if (!res.ok) {
    statusEl.className = "status-line err";
    statusEl.textContent = "Unable to verify UPI ID.";
    return;
  }

  const data = await res.json();
  if (data.registered) {
    statusEl.className = "status-line ok";
    statusEl.textContent = `Verified: ${data.name} (${data.upi_id})`;
  } else if (data.valid) {
    statusEl.className = "status-line warn";
    statusEl.textContent = data.message || "Valid format, not registered in NovaBank.";
  } else {
    statusEl.className = "status-line err";
    statusEl.textContent = data.message || "Invalid UPI ID format.";
  }
}

function confirmTransfer(isUpi) {
  const receiver = $("send-receiver").value.trim();
  const amount = parseFloat($("send-amount").value);
  const note = $("send-note").value.trim();

  if (!receiver) {
    showToast("Please enter a receiver identifier.");
    return;
  }
  if (isUpi && !receiver.includes("@")) {
    showToast("UPI Pay requires a UPI ID (e.g. priya@novabank). Use SEND for other identifiers.");
    return;
  }
  if (!amount || amount <= 0) {
    showToast("Please enter a valid amount greater than ₹0.");
    return;
  }

  const uri = `upi://pay?pa=${receiver.toLowerCase()}&am=${amount.toFixed(2)}&cu=INR`;
  const bodyHtml = isUpi
    ? `<p>Pay <strong>${formatINR(amount)}</strong> to <strong>${escapeHtml(receiver.toLowerCase())}</strong></p>
       <p class="muted" style="margin-top:8px;word-break:break-all;">UPI URI: ${escapeHtml(uri)}</p>
       <p class="muted" style="margin-top:6px;">Note: ${escapeHtml(note || "None")}</p>`
    : `<p>Send <strong>${formatINR(amount)}</strong> to <strong>${escapeHtml(receiver)}</strong>?</p>
       <p class="muted" style="margin-top:6px;">Note: ${escapeHtml(note || "None")}</p>`;

  openModal({
    title: isUpi ? "Confirm UPI Payment" : "Confirm Transfer",
    bodyHtml,
    buttons: [
      { label: "Cancel", onClick: closeModal },
      {
        label: isUpi ? "Pay Now" : "Confirm",
        className: isUpi ? "btn-upi" : "btn-primary",
        onClick: () => executeTransfer(isUpi, receiver, amount, note),
      },
    ],
  });
}

async function executeTransfer(isUpi, receiver, amount, note) {
  closeModal();
  const endpoint = isUpi ? "/transactions/upi/pay" : "/transactions/send";
  const payload = isUpi
    ? { pa: receiver.toLowerCase(), am: amount, tn: note || undefined, cu: "INR" }
    : { receiver_identifier: receiver, amount, note: note || undefined };

  const res = await apiFetch(endpoint, {
    method: "POST",
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    showToast(await parseError(res, "Transfer failed."));
    return;
  }

  const data = await res.json();
  $("send-receiver").value = "";
  $("send-amount").value = "";
  $("send-note").value = "";
  $("upi-check-status").textContent = "";

  showToast(data.upi_ref ? `UPI Payment sent! Ref: ${data.upi_ref}` : "Money sent successfully!");
  await refreshHomeData();
  switchTab("tab-home");
}

// ─── RECEIVE QR ─────────────────────────────────────────────
async function loadQrCode() {
  const amt = parseFloat($("qr-amount").value);
  const note = $("qr-note").value.trim();
  const params = new URLSearchParams();
  if (amt > 0) params.set("amount", amt.toFixed(2));
  if (note) params.set("note", note);

  const qs = params.toString();
  const res = await apiFetch(`/transactions/qr/payment${qs ? `?${qs}` : ""}`);
  if (!res.ok) return;

  const blob = await res.blob();
  if (state.qrObjectUrl) URL.revokeObjectURL(state.qrObjectUrl);
  state.qrObjectUrl = URL.createObjectURL(blob);
  $("receive-qr-img").src = state.qrObjectUrl;
}

async function copyText(text, successMsg) {
  try {
    await navigator.clipboard.writeText(text);
    showToast(successMsg);
  } catch {
    showToast(text);
  }
}

// ─── PROFILE MODALS ─────────────────────────────────────────
function openEditProfileModal() {
  const u = state.user;
  openModal({
    title: "Edit Profile",
    bodyHtml: `
      <label class="field">
        <span>Full Name</span>
        <input type="text" id="edit-name" value="${escapeHtml(u.full_name)}" />
      </label>
      <label class="field">
        <span>Phone Number</span>
        <input type="tel" id="edit-phone" value="${escapeHtml(u.phone)}" />
      </label>
      <label class="field">
        <span>UPI ID</span>
        <input type="text" id="edit-upi" value="${escapeHtml(u.upi_id)}" />
      </label>
    `,
    buttons: [
      { label: "Cancel", onClick: closeModal },
      {
        label: "Save Changes",
        className: "btn-primary",
        onClick: async () => {
          const payload = {
            full_name: $("edit-name").value.trim(),
            phone: $("edit-phone").value.trim(),
            upi_id: $("edit-upi").value.trim().toLowerCase(),
          };
          const res = await apiFetch("/users/profile", {
            method: "PUT",
            body: JSON.stringify(payload),
          });
          if (!res.ok) {
            showToast(await parseError(res, "Profile update failed."));
            return;
          }
          state.user = await res.json();
          renderUserDetails();
          await loadQrCode();
          closeModal();
          showToast("Profile updated!");
        },
      },
    ],
  });
}

function openChangePasswordModal() {
  openModal({
    title: "Change Password",
    bodyHtml: `
      <label class="field">
        <span>Current Password</span>
        <input type="password" id="pwd-old" />
      </label>
      <label class="field">
        <span>New Password (min 6 chars)</span>
        <input type="password" id="pwd-new" minlength="6" />
      </label>
    `,
    buttons: [
      { label: "Cancel", onClick: closeModal },
      {
        label: "Update Password",
        className: "btn-primary",
        onClick: async () => {
          const old_password = $("pwd-old").value;
          const new_password = $("pwd-new").value;
          const res = await apiFetch("/users/change-password", {
            method: "POST",
            body: JSON.stringify({ old_password, new_password }),
          });
          if (!res.ok) {
            showToast(await parseError(res, "Password change failed."));
            return;
          }
          closeModal();
          showToast("Password changed successfully!");
        },
      },
    ],
  });
}

function openInfoModal() {
  openModal({
    title: "Simulated Banking Info",
    bodyHtml: `
      <p>NovaBank is an educational full-stack mobile banking and UPI simulation built with FastAPI, SQLite, SQLAlchemy, and ReportLab.</p>
      <p style="margin-top:8px;"><strong>Demo Accounts (password: password123):</strong></p>
      <ul style="margin:6px 0 0 18px;">
        <li>rahul@demo.com (rahul@novabank)</li>
        <li>priya@demo.com (priya@novabank)</li>
        <li>arjun@demo.com (arjun@novabank)</li>
      </ul>
    `,
    buttons: [{ label: "OK", className: "btn-primary", onClick: closeModal }],
  });
}

// ─── EVENT WIRING ───────────────────────────────────────────
function wireEvents() {
  $("login-form").addEventListener("submit", handleLogin);
  $("register-form").addEventListener("submit", handleRegister);
  $("btn-open-demo").addEventListener("click", showDemoAccountsModal);
  $("btn-go-register").addEventListener("click", () => showView("view-register"));
  $("btn-go-login").addEventListener("click", () => showView("view-login"));

  $("modal-close-btn").addEventListener("click", closeModal);
  $("modal-backdrop").addEventListener("click", (e) => {
    if (e.target === $("modal-backdrop")) closeModal();
  });

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.querySelectorAll("[data-switch-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.switchTab));
  });

  $("btn-refresh-home").addEventListener("click", refreshHomeData);
  $("btn-toggle-balance").addEventListener("click", () => {
    state.balanceHidden = !state.balanceHidden;
    updateBalanceDisplay();
  });

  $("btn-open-deposit").addEventListener("click", () =>
    showAmountModal({
      title: "Demo Deposit",
      buttonText: "Deposit",
      className: "btn-secondary",
      onConfirm: executeDeposit,
    })
  );
  $("btn-open-withdraw").addEventListener("click", () =>
    showAmountModal({
      title: "Demo Withdraw",
      buttonText: "Withdraw",
      className: "btn-danger",
      onConfirm: executeWithdraw,
    })
  );

  $("btn-check-upi").addEventListener("click", checkUpiLive);
  $("btn-upi-pay").addEventListener("click", () => confirmTransfer(true));
  $("btn-send-money").addEventListener("click", () => confirmTransfer(false));

  $("btn-copy-upi").addEventListener("click", () =>
    copyText(state.user?.upi_id || "", "UPI ID copied to clipboard!")
  );
  $("btn-copy-acc").addEventListener("click", () =>
    copyText(
      `Account No: ${state.user?.account_number || ""} | IFSC: ${state.user?.ifsc_code || ""}`,
      "Account details copied to clipboard!"
    )
  );
  $("btn-refresh-qr").addEventListener("click", loadQrCode);

  $("btn-tx-search").addEventListener("click", loadAllTransactions);
  $("tx-search-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadAllTransactions();
  });
  document.querySelectorAll("#tx-filter-chips .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#tx-filter-chips .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.txFilter = chip.dataset.type;
      loadAllTransactions();
    });
  });

  $("btn-edit-profile").addEventListener("click", openEditProfileModal);
  $("btn-change-password").addEventListener("click", openChangePasswordModal);
  $("btn-app-info").addEventListener("click", openInfoModal);
  $("btn-logout").addEventListener("click", async () => {
    await apiFetch("/auth/logout", { method: "POST" }).catch(() => {});
    logoutLocal();
  });
}

(async function boot() {
  wireEvents();
  if (state.token) {
    try {
      await initDashboard();
      if (state.user) {
        showView("view-main");
        return;
      }
    } catch {
      // Fall back to login view
    }
  }
  showView("view-login");
})();
