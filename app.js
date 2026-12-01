const API_BASE =
  window.location.protocol === "file:" || (window.location.port && window.location.port !== "8000")
    ? "http://127.0.0.1:8000"
    : "";

const state = {
  selectedDay: getTodayWeekday(),
  adminMode: false,
  splitMode: "even",
  roommates: [],
  menuCache: [],
};

function getTodayWeekday() {
  const days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  return days[new Date().getDay()];
}

function showToast(message) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.add("hidden"), 2800);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function api(url, options = {}) {
  const fullUrl = url.startsWith("http") ? url : `${API_BASE}${url}`;
  let res;
  try {
    res = await fetch(fullUrl, options);
  } catch (_) {
    throw new Error("Cannot reach backend at http://127.0.0.1:8000 — run start_app.bat first.");
  }
  if (!res.ok) {
    let detail = "Request failed";
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  return res.json();
}

// ---------------------------------------------------------------------------
// Navigation & Modals
// ---------------------------------------------------------------------------

document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

document.querySelectorAll("[data-close-modal]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.getElementById(btn.dataset.closeModal).classList.add("hidden");
  });
});

// ---------------------------------------------------------------------------
// 1. MESS & CANTEEN BOARD
// ---------------------------------------------------------------------------

function initMessModule() {
  const dayBtns = document.querySelectorAll(".day-btn");
  dayBtns.forEach((btn) => {
    if (btn.dataset.day === state.selectedDay) btn.classList.add("active");
    btn.addEventListener("click", () => {
      state.selectedDay = btn.dataset.day;
      dayBtns.forEach((b) => b.classList.toggle("active", b === btn));
      loadMenu();
    });
  });

  document.getElementById("admin-mode-toggle").addEventListener("change", (e) => {
    state.adminMode = e.target.checked;
    document.getElementById("admin-panel").classList.toggle("hidden", !state.adminMode);
    renderMenu();
    loadComplaints();
  });

  document.getElementById("admin-status-filter").addEventListener("change", loadComplaints);

  document.getElementById("complaint-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/mess/complaints", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          category: document.getElementById("comp-category").value,
          meal_type: document.getElementById("comp-meal").value,
          topic: document.getElementById("comp-topic").value,
          description: document.getElementById("comp-desc").value,
          reporter: document.getElementById("comp-reporter").value || "Student",
        }),
      });
      e.target.reset();
      showToast("Feedback submitted to Mess Committee");
      loadComplaints();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("menu-edit-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const menuId = document.getElementById("edit-menu-id").value;
    try {
      await api(`/api/mess/menu/${menuId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          items: document.getElementById("edit-menu-items").value,
          timing: document.getElementById("edit-menu-timing").value,
          calories_note: document.getElementById("edit-menu-note").value,
          is_special: document.getElementById("edit-menu-special").checked,
        }),
      });
      document.getElementById("menu-modal").classList.add("hidden");
      showToast("Menu updated");
      loadMenu();
    } catch (err) {
      showToast(err.message);
    }
  });

  loadMenu();
  loadComplaints();
}

async function loadMenu() {
  const data = await api(`/api/mess/menu?day=${encodeURIComponent(state.selectedDay)}`);
  state.menuCache = data.menu;
  renderMenu();
}

function renderMenu() {
  const grid = document.getElementById("menu-grid");
  const mealIcons = {
    Breakfast: "☀️",
    Lunch: "🍛",
    Snacks: "☕",
    Dinner: "🌙",
  };

  grid.innerHTML = state.menuCache
    .map((m) => {
      const avg = Number(m.avg_rating || 0);
      const starsHtml = [1, 2, 3, 4, 5]
        .map(
          (s) =>
            `<button class="star-btn ${s <= Math.round(avg) ? "filled" : ""}" data-vote-id="${m.id}" data-rating="${s}" title="Rate ${s}/5">★</button>`
        )
        .join("");

      return `
        <article class="meal-card ${m.is_special ? "special" : ""}">
          <div>
            <div class="meal-top">
              <span class="meal-type">${mealIcons[m.meal_type] || "🍽️"} ${escapeHtml(m.meal_type)}</span>
              <div>
                ${state.selectedDay === "All" ? `<span class="badge">${escapeHtml(m.day_of_week)}</span>` : ""}
                ${m.is_special ? `<span class="badge badge-special">Special</span>` : ""}
              </div>
            </div>
            <p class="meal-items">${escapeHtml(m.items)}</p>
            <p class="meal-meta">🕒 ${escapeHtml(m.timing)}${m.calories_note ? " • " + escapeHtml(m.calories_note) : ""}</p>
          </div>
          <div>
            <div class="star-row">
              <div class="stars">${starsHtml}</div>
              <span class="rating-text">${avg ? avg.toFixed(1) + " / 5" : "No votes"} (${m.vote_count})</span>
            </div>
            ${
              state.adminMode
                ? `<div style="margin-top:8px; text-align:right;">
                     <button class="btn btn-sm btn-secondary" data-edit-menu="${m.id}">✏️ Edit Slot</button>
                   </div>`
                : ""
            }
          </div>
        </article>
      `;
    })
    .join("");

  grid.querySelectorAll("[data-vote-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api("/api/mess/vote", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            menu_id: Number(btn.dataset.voteId),
            rating: Number(btn.dataset.rating),
          }),
        });
        showToast(`Rated ${btn.dataset.rating}★ — thanks!`);
        loadMenu();
      } catch (err) {
        showToast(err.message);
      }
    });
  });

  grid.querySelectorAll("[data-edit-menu]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = state.menuCache.find((x) => x.id === Number(btn.dataset.editMenu));
      if (!item) return;
      document.getElementById("edit-menu-id").value = item.id;
      document.getElementById("menu-modal-title").textContent = `Edit ${item.day_of_week} ${item.meal_type}`;
      document.getElementById("edit-menu-items").value = item.items;
      document.getElementById("edit-menu-timing").value = item.timing;
      document.getElementById("edit-menu-note").value = item.calories_note || "";
      document.getElementById("edit-menu-special").checked = Boolean(item.is_special);
      document.getElementById("menu-modal").classList.remove("hidden");
    });
  });
}

async function loadComplaints() {
  const statusFilter = state.adminMode ? document.getElementById("admin-status-filter").value : "All";
  const data = await api(`/api/mess/complaints?status=${encodeURIComponent(statusFilter)}`);

  document.getElementById("complaint-count").textContent = `${data.complaints.length} issues`;

  const statusBadgeClass = (s) =>
    s === "Resolved" ? "badge-resolved" : s === "In Progress" ? "badge-progress" : "badge-open";

  const listEl = document.getElementById("complaints-list");
  listEl.innerHTML = data.complaints.length
    ? data.complaints
        .map(
          (c) => `
          <div class="complaint-item">
            <div class="complaint-top">
              <strong>${escapeHtml(c.topic)}</strong>
              <div>
                <span class="badge">${escapeHtml(c.category)}</span>
                <span class="badge ${statusBadgeClass(c.status)}">${escapeHtml(c.status)}</span>
              </div>
            </div>
            <p class="small" style="margin-bottom:6px;">${escapeHtml(c.description)}</p>
            <div class="complaint-actions">
              <span class="muted small">${escapeHtml(c.meal_type)} • by ${escapeHtml(c.reporter)}</span>
              <div style="display:flex; gap:6px; align-items:center;">
                <button class="btn btn-sm btn-secondary" data-upvote="${c.id}">👍 Me too (${c.upvotes})</button>
                ${
                  state.adminMode
                    ? `<select class="input-sm" data-status-select="${c.id}">
                         <option value="Open" ${c.status === "Open" ? "selected" : ""}>Open</option>
                         <option value="In Progress" ${c.status === "In Progress" ? "selected" : ""}>In Progress</option>
                         <option value="Resolved" ${c.status === "Resolved" ? "selected" : ""}>Resolved</option>
                       </select>`
                    : ""
                }
              </div>
            </div>
          </div>
        `
        )
        .join("")
    : `<p class="muted">No complaints match this filter.</p>`;

  listEl.querySelectorAll("[data-upvote]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api(`/api/mess/complaints/${btn.dataset.upvote}/upvote`, { method: "POST" });
      loadComplaints();
    });
  });

  listEl.querySelectorAll("[data-status-select]").forEach((sel) => {
    sel.addEventListener("change", async () => {
      await api(`/api/mess/complaints/${sel.dataset.statusSelect}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: sel.value }),
      });
      showToast(`Marked as ${sel.value}`);
      loadComplaints();
    });
  });

  // Recurring panel
  const recEl = document.getElementById("recurring-list");
  recEl.innerHTML = data.recurring.slice(0, 5).map(
    (r) => `
      <div class="recurring-row">
        <div>
          <strong>${escapeHtml(r.topic)}</strong>
          <div class="muted small">${escapeHtml(r.category)} • ${r.report_count} report(s) • ${r.active_count} active</div>
        </div>
        <span class="badge">${r.total_impact} votes</span>
      </div>
    `
  ).join("");

  const maxImpact = Math.max(1, ...data.category_stats.map((c) => c.impact || 0));
  document.getElementById("category-bars").innerHTML = data.category_stats
    .map(
      (c) => `
      <div class="bar-row">
        <div style="display:flex; justify-content:space-between; font-size:0.86rem;">
          <strong>${escapeHtml(c.category)}</strong>
          <span>${c.count} reports (${c.impact} impact)</span>
        </div>
        <div class="bar-track">
          <div class="bar-fill" style="width:${Math.round(((c.impact || 0) / maxImpact) * 100)}%"></div>
        </div>
      </div>
    `
    )
    .join("");
}

// ---------------------------------------------------------------------------
// 2. ROOMMATE / FLAT EXPENSE SPLITTER
// ---------------------------------------------------------------------------

function initExpenseModule() {
  document.getElementById("exp-date").value = new Date().toISOString().slice(0, 10);

  document.getElementById("open-roommate-btn").addEventListener("click", () => {
    document.getElementById("roommate-modal").classList.remove("hidden");
  });

  document.getElementById("roommate-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/roommates", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("rm-name").value,
          room_no: document.getElementById("rm-room").value,
          color: document.getElementById("rm-color").value,
        }),
      });
      e.target.reset();
      document.getElementById("roommate-modal").classList.add("hidden");
      showToast("Roommate added");
      loadExpenseSummary();
    } catch (err) {
      showToast(err.message);
    }
  });

  document.querySelectorAll("[data-split]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.splitMode = btn.dataset.split;
      document.querySelectorAll("[data-split]").forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("even-split-box").classList.toggle("hidden", state.splitMode !== "even");
      document.getElementById("itemized-split-box").classList.toggle("hidden", state.splitMode !== "itemized");
      if (state.splitMode === "itemized" && document.getElementById("line-items-container").children.length === 0) {
        addLineItemRow();
      }
    });
  });

  document.getElementById("add-line-item-btn").addEventListener("click", () => addLineItemRow());

  document.getElementById("expense-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      title: document.getElementById("exp-title").value,
      category: document.getElementById("exp-category").value,
      paid_by: Number(document.getElementById("exp-paid-by").value),
      split_mode: state.splitMode,
      expense_date: document.getElementById("exp-date").value,
      notes: document.getElementById("exp-notes").value,
    };

    if (state.splitMode === "even") {
      payload.total_amount = Number(document.getElementById("exp-amount").value);
      payload.participant_ids = Array.from(
        document.querySelectorAll("#even-participants input:checked")
      ).map((cb) => Number(cb.value));
    } else {
      const items = [];
      document.querySelectorAll(".line-item-row").forEach((row) => {
        const label = row.querySelector(".li-label").value.trim();
        const amount = Number(row.querySelector(".li-amount").value);
        const rids = Array.from(row.querySelectorAll(".li-member:checked")).map((cb) => Number(cb.value));
        if (label && amount > 0 && rids.length > 0) {
          items.push({ item_label: label, amount, roommate_ids: rids });
        }
      });
      payload.items = items;
    }

    try {
      await api("/api/expenses", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      e.target.reset();
      document.getElementById("exp-date").value = new Date().toISOString().slice(0, 10);
      document.getElementById("line-items-container").innerHTML = "";
      updateItemizedTotal();
      showToast("Expense logged & balances updated");
      loadExpenseSummary();
    } catch (err) {
      showToast(err.message);
    }
  });

  loadExpenseSummary();
}

function addLineItemRow() {
  const container = document.getElementById("line-items-container");
  const row = document.createElement("div");
  row.className = "line-item-row";

  const memberChips = state.roommates
    .map(
      (rm) => `
      <label class="chip-check">
        <input type="checkbox" class="li-member" value="${rm.id}" checked />
        <span>${escapeHtml(rm.name)}</span>
      </label>
    `
    )
    .join("");

  row.innerHTML = `
    <div class="line-item-top">
      <input type="text" class="li-label" placeholder="Item (e.g., Paneer Roll)" required />
      <input type="number" class="li-amount" step="0.01" min="1" placeholder="₹ Amount" required />
      <button type="button" class="btn btn-sm btn-danger-ghost li-remove">✕</button>
    </div>
    <div class="chip-check-group">${memberChips}</div>
  `;

  row.querySelector(".li-amount").addEventListener("input", updateItemizedTotal);
  row.querySelector(".li-remove").addEventListener("click", () => {
    row.remove();
    updateItemizedTotal();
  });

  container.appendChild(row);
}

function updateItemizedTotal() {
  let sum = 0;
  document.querySelectorAll(".line-item-row .li-amount").forEach((inp) => {
    sum += Number(inp.value) || 0;
  });
  document.getElementById("itemized-computed-total").textContent = `₹${sum.toFixed(2)}`;
}

async function loadExpenseSummary() {
  const data = await api("/api/expenses/summary");
  state.roommates = data.roommates;

  document.getElementById("kpi-total-spend").textContent = `₹${data.total_spend.toFixed(2)}`;
  document.getElementById("kpi-expense-count").textContent = data.expenses.length;
  document.getElementById("kpi-transfer-count").textContent = data.transfers.length;

  // Populate payer dropdown & even-split checkboxes
  const paidBySelect = document.getElementById("exp-paid-by");
  const currentPayer = paidBySelect.value;
  paidBySelect.innerHTML = data.roommates
    .map((rm) => `<option value="${rm.id}">${escapeHtml(rm.name)} (${escapeHtml(rm.room_no)})</option>`)
    .join("");
  if (currentPayer) paidBySelect.value = currentPayer;

  document.getElementById("even-participants").innerHTML = data.roommates
    .map(
      (rm) => `
      <label class="chip-check">
        <input type="checkbox" value="${rm.id}" checked />
        <span>${escapeHtml(rm.name)}</span>
      </label>
    `
    )
    .join("");

  // Who Owes Whom
  const transfersEl = document.getElementById("transfers-list");
  transfersEl.innerHTML = data.transfers.length
    ? data.transfers
        .map(
          (t) => `
          <div class="transfer-card">
            <div>
              <strong>${escapeHtml(t.from_name)}</strong>
              <span class="muted"> owes </span>
              <strong>${escapeHtml(t.to_name)}</strong>
            </div>
            <div style="display:flex; align-items:center; gap:8px;">
              <strong>₹${t.amount.toFixed(2)}</strong>
              <button class="btn btn-sm btn-success" data-settle='${JSON.stringify({
                from_roommate: t.from_id,
                to_roommate: t.to_id,
                amount: t.amount,
              })}'>Settle Up</button>
            </div>
          </div>
        `
        )
        .join("")
    : `<p class="muted" style="margin-top:8px;">🎉 Everyone is completely settled up!</p>`;

  transfersEl.querySelectorAll("[data-settle]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const payload = JSON.parse(btn.dataset.settle);
      await api("/api/settlements", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast("Settlement recorded!");
      loadExpenseSummary();
    });
  });

  // Net Balances
  document.getElementById("balances-list").innerHTML = data.roommates
    .map((rm) => {
      const cls = rm.net_balance > 0.01 ? "positive" : rm.net_balance < -0.01 ? "negative" : "muted";
      const label =
        rm.net_balance > 0.01
          ? `Gets back ₹${rm.net_balance.toFixed(2)}`
          : rm.net_balance < -0.01
          ? `Owes ₹${Math.abs(rm.net_balance).toFixed(2)}`
          : "Settled";
      return `
        <div class="balance-row">
          <div>
            <span class="avatar-dot" style="background:${escapeHtml(rm.color)}"></span>
            <strong>${escapeHtml(rm.name)}</strong>
            <div class="muted small">Paid ₹${rm.total_paid.toFixed(2)} • Share ₹${rm.total_share.toFixed(2)}</div>
          </div>
          <span class="${cls}">${label}</span>
        </div>
      `;
    })
    .join("");

  // Settlements History
  document.getElementById("settlements-list").innerHTML = data.settlements.length
    ? data.settlements
        .map(
          (s) => `
          <div class="balance-row small">
            <span><strong>${escapeHtml(s.from_name)}</strong> paid <strong>${escapeHtml(s.to_name)}</strong></span>
            <span class="positive">₹${Number(s.amount).toFixed(2)}</span>
          </div>
        `
        )
        .join("")
    : `<p class="muted small">No settlements recorded yet.</p>`;

  // Expenses Ledger
  const expEl = document.getElementById("expenses-list");
  expEl.innerHTML = data.expenses.length
    ? data.expenses
        .map(
          (exp) => `
          <div class="expense-card">
            <div class="expense-head">
              <div>
                <strong>${escapeHtml(exp.title)}</strong>
                <div class="muted small">
                  ${escapeHtml(exp.category)} • ${escapeHtml(exp.expense_date)} • Paid by <strong>${escapeHtml(exp.paid_by_name)}</strong>
                  (${exp.split_mode === "itemized" ? "By Item" : "Even Split"})
                </div>
              </div>
              <div style="text-align:right;">
                <strong>₹${Number(exp.total_amount).toFixed(2)}</strong>
                <div>
                  <button class="btn btn-sm btn-danger-ghost" data-del-exp="${exp.id}" style="margin-top:4px;">Delete</button>
                </div>
              </div>
            </div>
            ${exp.notes ? `<p class="muted small" style="margin:6px 0 0;">${escapeHtml(exp.notes)}</p>` : ""}
            <div class="share-pills">
              ${exp.shares
                .map(
                  (s) =>
                    `<span class="share-pill">${escapeHtml(s.roommate_name)}: ₹${Number(s.share_amount).toFixed(2)}${
                      exp.split_mode === "itemized" ? " (" + escapeHtml(s.item_label) + ")" : ""
                    }</span>`
                )
                .join("")}
            </div>
          </div>
        `
        )
        .join("")
    : `<p class="muted">No expenses logged yet.</p>`;

  expEl.querySelectorAll("[data-del-exp]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api(`/api/expenses/${btn.dataset.delExp}`, { method: "DELETE" });
      showToast("Expense removed");
      loadExpenseSummary();
    });
  });
}

// ---------------------------------------------------------------------------
// 3. CAMPUS LOST & FOUND BOARD
// ---------------------------------------------------------------------------

function initLostFoundModule() {
  document.getElementById("open-lf-modal-btn").addEventListener("click", () => {
    document.getElementById("lf-modal").classList.remove("hidden");
  });

  ["lf-search", "lf-type-filter", "lf-status-filter", "lf-cat-filter"].forEach((id) => {
    document.getElementById(id).addEventListener("input", loadLostFound);
    document.getElementById(id).addEventListener("change", loadLostFound);
  });

  document.getElementById("lf-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    try {
      await api("/api/lost-found", {
        method: "POST",
        body: formData,
      });
      e.target.reset();
      document.getElementById("lf-modal").classList.add("hidden");
      showToast("Notice published to Campus Board");
      loadLostFound();
    } catch (err) {
      showToast(err.message);
    }
  });

  loadLostFound();
}

async function loadLostFound() {
  const params = new URLSearchParams({
    q: document.getElementById("lf-search").value,
    post_type: document.getElementById("lf-type-filter").value,
    status: document.getElementById("lf-status-filter").value,
    category: document.getElementById("lf-cat-filter").value,
  });

  const data = await api(`/api/lost-found?${params.toString()}`);
  const grid = document.getElementById("lf-grid");

  const catEmoji = {
    "ID Card": "🪪",
    "Charger / Electronics": "🔌",
    "Books & Notes": "📘",
    "Keys & Wallet": "🔑",
    "Bottle / Accessories": "🧴",
  };

  grid.innerHTML = data.items.length
    ? data.items
        .map(
          (item) => `
          <article class="lf-card ${item.is_claimed ? "claimed" : ""}">
            ${
              item.photo_url
                ? `<img class="lf-photo" src="${escapeHtml(item.photo_url.startsWith("/") ? API_BASE + item.photo_url : item.photo_url)}" alt="${escapeHtml(item.title)}" />`
                : `<div class="lf-placeholder">${catEmoji[item.category] || "📦"}</div>`
            }
            <div class="lf-body">
              <div class="lf-badges">
                <span class="badge ${item.post_type === "Lost" ? "badge-lost" : "badge-found"}">${escapeHtml(item.post_type)}</span>
                <span class="badge ${item.is_claimed ? "badge-resolved" : ""}">${
            item.is_claimed ? "✓ Claimed" : escapeHtml(item.category)
          }</span>
              </div>
              <h3 style="margin-bottom:2px; font-size:1.05rem;">${escapeHtml(item.title)}</h3>
              <p class="muted small">📍 ${escapeHtml(item.location)}</p>
              ${item.description ? `<p class="small" style="margin-bottom:4px;">${escapeHtml(item.description)}</p>` : ""}
              <p class="small"><strong>Contact:</strong> ${escapeHtml(item.contact_info)}</p>
              ${
                item.is_claimed && item.claimed_by
                  ? `<p class="small positive" style="margin-bottom:0;">Claimed (${escapeHtml(item.claimed_by)})</p>`
                  : ""
              }
              <div class="lf-footer">
                <button class="btn btn-sm ${item.is_claimed ? "btn-secondary" : "btn-success"}" data-toggle-claim="${item.id}" data-claimed="${item.is_claimed}">
                  ${item.is_claimed ? "Reopen Notice" : "✓ Mark as Claimed"}
                </button>
                <button class="btn btn-sm btn-danger-ghost" data-del-lf="${item.id}">Delete</button>
              </div>
            </div>
          </article>
        `
        )
        .join("")
    : `<div class="card"><p class="muted">No items found matching your filters.</p></div>`;

  grid.querySelectorAll("[data-toggle-claim]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const currentlyClaimed = btn.dataset.claimed === "1";
      let claimedBy = "";
      if (!currentlyClaimed) {
        claimedBy = window.prompt("Optional: Who claimed / returned this item?", "Owner") || "Owner";
      }
      await api(`/api/lost-found/${btn.dataset.toggleClaim}/toggle-claim`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ claimed_by: claimedBy }),
      });
      showToast(currentlyClaimed ? "Item reopened" : "Marked as claimed");
      loadLostFound();
    });
  });

  grid.querySelectorAll("[data-del-lf]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await api(`/api/lost-found/${btn.dataset.delLf}`, { method: "DELETE" });
      showToast("Notice deleted");
      loadLostFound();
    });
  });
}

// ---------------------------------------------------------------------------
// Bootstrap
// ---------------------------------------------------------------------------

initMessModule();
initExpenseModule();
initLostFoundModule();
