const state = {
  users: [],
  currentUserId: null,
  activeTab: "find",
  listings: [],
  claims: [],
  donorClaims: [],
  pollTimer: null,
  countdownTimer: null,
  expiryRefreshPending: false,
  chatHistory: [],
};

const els = {
  userSelect: document.getElementById("user-select"),
  userRoleNote: document.getElementById("user-role-note"),
  tabBtns: document.querySelectorAll(".tab-btn"),
  tabPanels: {
    find: document.getElementById("tab-find"),
    donate: document.getElementById("tab-donate"),
    impact: document.getElementById("tab-impact"),
  },
  filterDiet: document.getElementById("filter-diet"),
  allergenFilters: document.getElementById("allergen-filters"),
  allergenUnknownNote: document.getElementById("allergen-unknown-note"),
  findFeedback: document.getElementById("find-feedback"),
  feedLoading: document.getElementById("feed-loading"),
  feedEmpty: document.getElementById("feed-empty"),
  feedList: document.getElementById("feed-list"),
  claimerHoldsSection: document.getElementById("claimer-holds-section"),
  holdsEmpty: document.getElementById("holds-empty"),
  holdsList: document.getElementById("holds-list"),
  donorRoleWarning: document.getElementById("donor-role-warning"),
  parseForm: document.getElementById("parse-form"),
  donorMessage: document.getElementById("donor-message"),
  parseBtn: document.getElementById("parse-btn"),
  parseStatus: document.getElementById("parse-status"),
  parseFeedback: document.getElementById("parse-feedback"),
  listingForm: document.getElementById("listing-form"),
  postFood: document.getElementById("post-food"),
  postTotal: document.getElementById("post-total"),
  postDiet: document.getElementById("post-diet"),
  postLocation: document.getElementById("post-location"),
  postExpires: document.getElementById("post-expires"),
  postAllergens: document.getElementById("post-allergens"),
  postAllergensUnknown: document.getElementById("post-allergens-unknown"),
  postListingBtn: document.getElementById("post-listing-btn"),
  postFeedback: document.getElementById("post-feedback"),
  verifyForm: document.getElementById("verify-form"),
  verifyCode: document.getElementById("verify-code"),
  verifyBtn: document.getElementById("verify-btn"),
  verifyFeedback: document.getElementById("verify-feedback"),
  donorClaimsEmpty: document.getElementById("donor-claims-empty"),
  donorClaimsList: document.getElementById("donor-claims-list"),
  statsFeedback: document.getElementById("stats-feedback"),
  statsLoading: document.getElementById("stats-loading"),
  statMealsSaved: document.getElementById("stat-meals-saved"),
  statMealsRecovered: document.getElementById("stat-meals-recovered"),
  topDonorsEmpty: document.getElementById("top-donors-empty"),
  topDonorsList: document.getElementById("top-donors-list"),
  chatPanel: document.getElementById("chat-panel"),
  chatToggleBtn: document.getElementById("chat-toggle-btn"),
  chatCloseBtn: document.getElementById("chat-close-btn"),
  chatMessages: document.getElementById("chat-messages"),
  chatForm: document.getElementById("chat-form"),
  chatInput: document.getElementById("chat-input"),
  chatSendBtn: document.getElementById("chat-send-btn"),
};

function currentUser() {
  return state.users.find((u) => u.id === state.currentUserId) || null;
}

function showNotice(el, message, type) {
  el.textContent = message;
  el.className = `notice notice-${type}`;
  el.classList.remove("hidden");
}

function clearNotice(el) {
  el.textContent = "";
  el.className = "notice hidden";
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function formatIstShort(isoStr) {
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return isoStr;
  return dt.toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }) + " IST";
}

function toIstInputValue(dateObj) {
  // Format a Date as YYYY-MM-DDTHH:MM in IST (+05:30)
  const istMs = dateObj.getTime() + 330 * 60 * 1000;
  const istDate = new Date(istMs);
  const pad = (n) => String(n).padStart(2, "0");
  return (
    `${istDate.getUTCFullYear()}-${pad(istDate.getUTCMonth() + 1)}-${pad(istDate.getUTCDate())}` +
    `T${pad(istDate.getUTCHours())}:${pad(istDate.getUTCMinutes())}`
  );
}

function setDefaultExpiryInput() {
  const twoHoursLater = new Date(Date.now() + 2 * 60 * 60 * 1000);
  els.postExpires.value = toIstInputValue(twoHoursLater);
}

function formatCountdown(targetIso) {
  const diffSec = Math.floor((new Date(targetIso).getTime() - Date.now()) / 1000);
  if (diffSec <= 0) {
    return { text: "Expired", urgent: true, expired: true };
  }
  const hrs = Math.floor(diffSec / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  const secs = diffSec % 60;
  const pad = (n) => String(n).padStart(2, "0");
  if (hrs > 0) {
    return { text: `${hrs}h ${mins}m left`, urgent: false, expired: false };
  }
  return {
    text: `${pad(mins)}:${pad(secs)} left`,
    urgent: diffSec < 30 * 60,
    expired: false,
  };
}

function formatHoldCountdown(targetIso) {
  const diffSec = Math.floor((new Date(targetIso).getTime() - Date.now()) / 1000);
  if (diffSec <= 0) {
    return { text: "Hold ended", urgent: true, expired: true };
  }
  const mins = Math.floor(diffSec / 60);
  const secs = diffSec % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return {
    text: `Hold: ${pad(mins)}:${pad(secs)}`,
    urgent: diffSec < 120,
    expired: false,
  };
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : null;
  if (!res.ok) {
    const msg = (data && data.detail) || `Request failed (${res.status})`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

async function loadUsers() {
  const users = await apiFetch("/users");
  state.users = users;
  els.userSelect.innerHTML = "";

  const donors = users.filter((u) => u.role === "donor");
  const claimers = users.filter((u) => u.role === "claimer");

  const addGroup = (label, list) => {
    const group = document.createElement("optgroup");
    group.label = label;
    for (const u of list) {
      const opt = document.createElement("option");
      opt.value = String(u.id);
      opt.textContent = `${u.name} (${u.role})`;
      group.appendChild(opt);
    }
    els.userSelect.appendChild(group);
  };

  addGroup("Claimers", claimers);
  addGroup("Donors", donors);

  const savedId = Number(localStorage.getItem("secondserve_user_id"));
  const validSaved = users.find((u) => u.id === savedId);
  const defaultUser = validSaved || claimers[0] || users[0] || null;
  if (defaultUser) {
    state.currentUserId = defaultUser.id;
    els.userSelect.value = String(defaultUser.id);
  }
  syncRoleUi();
}

function syncRoleUi() {
  const user = currentUser();
  if (!user) {
    els.userRoleNote.textContent = "";
    return;
  }
  els.userRoleNote.textContent = user.role === "donor" ? "Role: Donor" : "Role: Claimer";

  const isDonor = user.role === "donor";
  els.donorRoleWarning.classList.toggle("hidden", isDonor);
  els.postListingBtn.disabled = !isDonor;
  els.verifyBtn.disabled = !isDonor;

  els.claimerHoldsSection.classList.toggle("hidden", isDonor);
}

function getSelectedExcludedAllergens() {
  const boxes = els.allergenFilters.querySelectorAll('input[type="checkbox"]:checked');
  return Array.from(boxes).map((b) => b.value);
}

async function refreshFeedAndHolds() {
  const diet = els.filterDiet.value;
  const excluded = getSelectedExcludedAllergens();
  els.allergenUnknownNote.classList.toggle("hidden", excluded.length === 0);

  const params = new URLSearchParams();
  if (diet) params.set("diet", diet);
  if (excluded.length > 0) params.set("exclude_allergens", excluded.join(","));

  try {
    const listings = await apiFetch(`/listings?${params.toString()}`);
    state.listings = listings;
    els.feedLoading.classList.add("hidden");
    renderFeed();
  } catch (err) {
    els.feedLoading.classList.add("hidden");
    showNotice(els.findFeedback, err.message, "error");
  }

  const user = currentUser();
  if (user && user.role === "claimer") {
    try {
      const claims = await apiFetch(`/claims?claimer_id=${user.id}`);
      state.claims = claims;
      renderClaimerHolds();
    } catch (err) {
      showNotice(els.findFeedback, err.message, "error");
    }
  }
}

function renderFeed() {
  const user = currentUser();
  const isClaimer = user && user.role === "claimer";

  els.feedList.innerHTML = "";
  if (state.listings.length === 0) {
    els.feedEmpty.classList.remove("hidden");
    return;
  }
  els.feedEmpty.classList.add("hidden");

  for (const item of state.listings) {
    const li = document.createElement("li");
    li.className = "listing-item";

    const cd = formatCountdown(item.expires_at);
    const allergenText = item.allergens_unknown
      ? "Allergens: unknown"
      : item.allergens && item.allergens.length > 0
      ? `Allergens: ${item.allergens.join(", ")}`
      : "Allergens: none";

    li.innerHTML = `
      <div class="listing-top">
        <span class="listing-food">${escapeHtml(item.food)}</span>
        <span class="listing-portions">${item.remaining} of ${item.total} left</span>
      </div>
      <div class="listing-meta">
        <span>Location: ${escapeHtml(item.location)}</span>
        <span class="${cd.urgent ? "urgent-text" : ""}" data-expires-at="${escapeHtml(item.expires_at)}">
          ${cd.text} (until ${escapeHtml(formatIstShort(item.expires_at))})
        </span>
      </div>
      <div class="listing-submeta">
        Diet: ${escapeHtml(item.diet)} | ${escapeHtml(allergenText)} | Posted by ${escapeHtml(item.donor_name || "Donor")}
      </div>
    `;

    const bar = document.createElement("div");
    bar.className = "reserve-bar";
    if (isClaimer) {
      const qtyInput = document.createElement("input");
      qtyInput.type = "number";
      qtyInput.min = "1";
      qtyInput.max = String(item.remaining);
      qtyInput.value = "1";
      qtyInput.className = "input-control qty-input";
      qtyInput.setAttribute("aria-label", `Quantity for ${item.food}`);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-primary";
      btn.textContent = "Reserve food";
      btn.addEventListener("click", () => handleReserve(item.id, Number(qtyInput.value), btn));

      bar.appendChild(qtyInput);
      bar.appendChild(btn);
    } else {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "Switch to a claimer user to reserve portions.";
      bar.appendChild(note);
    }

    li.appendChild(bar);
    els.feedList.appendChild(li);
  }
}

function renderClaimerHolds() {
  els.holdsList.innerHTML = "";
  if (state.claims.length === 0) {
    els.holdsEmpty.classList.remove("hidden");
    return;
  }
  els.holdsEmpty.classList.add("hidden");

  for (const claim of state.claims) {
    const li = document.createElement("li");
    li.className = "listing-item";

    let statusLine = `Status: ${claim.status}`;
    let holdHtml = "";
    if (claim.status === "reserved") {
      const hc = formatHoldCountdown(claim.hold_until);
      holdHtml = `<span class="${hc.urgent ? "urgent-text" : ""}" data-hold-until="${escapeHtml(claim.hold_until)}">${hc.text}</span>`;
    }

    li.innerHTML = `
      <div class="listing-top">
        <span class="listing-food">${escapeHtml(claim.food)} (${claim.qty} portions)</span>
        <span class="code-badge">${escapeHtml(claim.pickup_code)}</span>
      </div>
      <div class="listing-meta">
        <span>Location: ${escapeHtml(claim.location)}</span>
        <span>${escapeHtml(statusLine)}</span>
        ${holdHtml}
      </div>
    `;
    els.holdsList.appendChild(li);
  }
}

async function handleReserve(listingId, qty, btn) {
  const user = currentUser();
  if (!user || user.role !== "claimer") {
    showNotice(els.findFeedback, "Select a claimer user first.", "error");
    return;
  }
  if (!Number.isInteger(qty) || qty < 1) {
    showNotice(els.findFeedback, "Quantity must be at least 1.", "error");
    return;
  }

  btn.disabled = true;
  clearNotice(els.findFeedback);
  try {
    const claim = await apiFetch("/claims", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ listing_id: listingId, claimer_id: user.id, qty }),
    });
    showNotice(
      els.findFeedback,
      `Reserved ${claim.qty} portions. Pickup code: ${claim.pickup_code}. Collect before ${formatIstShort(claim.hold_until)}.`,
      "success"
    );
    await refreshFeedAndHolds();
  } catch (err) {
    showNotice(els.findFeedback, err.message, "error");
    await refreshFeedAndHolds();
  } finally {
    btn.disabled = false;
  }
}

async function refreshDonorClaims() {
  const user = currentUser();
  if (!user || user.role !== "donor") {
    els.donorClaimsList.innerHTML = "";
    els.donorClaimsEmpty.classList.remove("hidden");
    return;
  }
  try {
    const claims = await apiFetch(`/claims?donor_id=${user.id}`);
    state.donorClaims = claims;
    els.donorClaimsList.innerHTML = "";
    if (claims.length === 0) {
      els.donorClaimsEmpty.classList.remove("hidden");
      return;
    }
    els.donorClaimsEmpty.classList.add("hidden");

    for (const c of claims) {
      const li = document.createElement("li");
      li.className = "listing-item";
      let holdHtml = "";
      if (c.status === "reserved") {
        const hc = formatHoldCountdown(c.hold_until);
        holdHtml = `<span class="${hc.urgent ? "urgent-text" : ""}" data-hold-until="${escapeHtml(c.hold_until)}">${hc.text}</span>`;
      }
      li.innerHTML = `
        <div class="listing-top">
          <span class="listing-food">${escapeHtml(c.food)} - ${c.qty} portions</span>
          <span class="listing-submeta">Status: <strong>${escapeHtml(c.status)}</strong></span>
        </div>
        <div class="listing-meta">
          <span>Claimer: ${escapeHtml(c.claimer_name)}</span>
          ${holdHtml}
        </div>
      `;
      els.donorClaimsList.appendChild(li);
    }
  } catch (err) {
    showNotice(els.verifyFeedback, err.message, "error");
  }
}

async function refreshStats() {
  try {
    const stats = await apiFetch("/stats");
    els.statsLoading.classList.add("hidden");
    clearNotice(els.statsFeedback);
    els.statMealsSaved.textContent = String(stats.meals_saved);
    els.statMealsRecovered.textContent = String(stats.meals_recovered_from_no_shows);

    els.topDonorsList.innerHTML = "";
    if (!stats.top_donors || stats.top_donors.length === 0) {
      els.topDonorsEmpty.classList.remove("hidden");
      return;
    }
    els.topDonorsEmpty.classList.add("hidden");
    for (const d of stats.top_donors) {
      const li = document.createElement("li");
      li.textContent = `${d.name} - ${d.meals_saved} meals saved`;
      els.topDonorsList.appendChild(li);
    }
  } catch (err) {
    els.statsLoading.classList.add("hidden");
    showNotice(els.statsFeedback, err.message, "error");
  }
}

function refreshActiveTab() {
  if (state.activeTab === "find") {
    return refreshFeedAndHolds();
  }
  if (state.activeTab === "donate") {
    return refreshDonorClaims();
  }
  if (state.activeTab === "impact") {
    return refreshStats();
  }
  return Promise.resolve();
}

function switchTab(tabName) {
  state.activeTab = tabName;
  for (const btn of els.tabBtns) {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  }
  for (const [name, panel] of Object.entries(els.tabPanels)) {
    panel.classList.toggle("hidden", name !== tabName);
    panel.classList.toggle("active", name === tabName);
  }
  refreshActiveTab();
}

function tickCountdowns() {
  let expiredNow = false;
  document.querySelectorAll("[data-expires-at]").forEach((el) => {
    const iso = el.getAttribute("data-expires-at");
    const cd = formatCountdown(iso);
    el.textContent = `${cd.text} (until ${formatIstShort(iso)})`;
    el.classList.toggle("urgent-text", cd.urgent);
    if (cd.expired) expiredNow = true;
  });
  document.querySelectorAll("[data-hold-until]").forEach((el) => {
    const iso = el.getAttribute("data-hold-until");
    const hc = formatHoldCountdown(iso);
    el.textContent = hc.text;
    el.classList.toggle("urgent-text", hc.urgent);
    if (hc.expired) expiredNow = true;
  });

  if (expiredNow && !state.expiryRefreshPending) {
    state.expiryRefreshPending = true;
    setTimeout(async () => {
      await refreshActiveTab();
      state.expiryRefreshPending = false;
    }, 300);
  }
}

// Event listeners
els.tabBtns.forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

els.userSelect.addEventListener("change", () => {
  state.currentUserId = Number(els.userSelect.value);
  localStorage.setItem("secondserve_user_id", String(state.currentUserId));
  clearNotice(els.findFeedback);
  clearNotice(els.postFeedback);
  clearNotice(els.verifyFeedback);
  syncRoleUi();
  refreshActiveTab();
});

els.filterDiet.addEventListener("change", refreshFeedAndHolds);
els.allergenFilters.addEventListener("change", refreshFeedAndHolds);

els.postAllergensUnknown.addEventListener("change", () => {
  const unknown = els.postAllergensUnknown.checked;
  els.postAllergens.disabled = unknown;
  if (unknown) els.postAllergens.value = "";
});

els.parseForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = els.donorMessage.value.trim();
  if (!text) {
    showNotice(els.parseFeedback, "Type a short food description first.", "error");
    return;
  }

  els.parseBtn.disabled = true;
  els.parseStatus.textContent = "Extracting details...";
  clearNotice(els.parseFeedback);

  try {
    const parsed = await apiFetch("/listings/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });

    if (parsed.food) els.postFood.value = parsed.food;
    if (parsed.total) els.postTotal.value = String(parsed.total);
    if (parsed.diet) els.postDiet.value = parsed.diet;
    if (parsed.location) els.postLocation.value = parsed.location;
    if (parsed.expires_at) {
      els.postExpires.value = toIstInputValue(new Date(parsed.expires_at));
    } else {
      els.postExpires.value = "";
    }

    if (parsed.allergens_unknown) {
      els.postAllergensUnknown.checked = true;
      els.postAllergens.value = "";
      els.postAllergens.disabled = true;
    } else {
      els.postAllergensUnknown.checked = false;
      els.postAllergens.disabled = false;
      els.postAllergens.value = (parsed.allergens || []).join(", ");
    }

    if (parsed.warning) {
      showNotice(els.parseFeedback, parsed.warning, "info");
    } else {
      showNotice(els.parseFeedback, "Details extracted. Review and confirm below.", "success");
    }
  } catch (err) {
    showNotice(els.parseFeedback, err.message, "error");
  } finally {
    els.parseBtn.disabled = false;
    els.parseStatus.textContent = "";
  }
});

els.listingForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const user = currentUser();
  if (!user || user.role !== "donor") {
    showNotice(els.postFeedback, "Switch to a donor user first.", "error");
    return;
  }

  const expiresVal = els.postExpires.value;
  if (!expiresVal) {
    showNotice(els.postFeedback, "Select an expiry date and time.", "error");
    return;
  }

  const unknownAllergens = els.postAllergensUnknown.checked;
  const allergensList = unknownAllergens
    ? null
    : els.postAllergens.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

  els.postListingBtn.disabled = true;
  clearNotice(els.postFeedback);

  try {
    const created = await apiFetch("/listings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        donor_id: user.id,
        food: els.postFood.value.trim(),
        total: Number(els.postTotal.value),
        diet: els.postDiet.value,
        location: els.postLocation.value.trim(),
        allergens: allergensList,
        allergens_unknown: unknownAllergens,
        expires_at: `${expiresVal}:00+05:30`,
      }),
    });

    showNotice(
      els.postFeedback,
      `Posted "${created.food}" (${created.total} portions) at ${created.location}.`,
      "success"
    );
    els.listingForm.reset();
    els.donorMessage.value = "";
    els.postAllergens.disabled = false;
    setDefaultExpiryInput();
    clearNotice(els.parseFeedback);
    await refreshDonorClaims();
  } catch (err) {
    showNotice(els.postFeedback, err.message, "error");
  } finally {
    syncRoleUi();
  }
});

els.verifyForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const user = currentUser();
  if (!user || user.role !== "donor") {
    showNotice(els.verifyFeedback, "Switch to a donor user first.", "error");
    return;
  }

  const code = els.verifyCode.value.trim().toUpperCase();
  if (!code) return;

  els.verifyBtn.disabled = true;
  clearNotice(els.verifyFeedback);
  try {
    const verified = await apiFetch("/claims/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ donor_id: user.id, pickup_code: code }),
    });
    showNotice(
      els.verifyFeedback,
      `Code ${verified.pickup_code} verified. ${verified.qty} portions of ${verified.food} marked collected.`,
      "success"
    );
    els.verifyCode.value = "";
    await refreshDonorClaims();
  } catch (err) {
    showNotice(els.verifyFeedback, err.message, "error");
  } finally {
    syncRoleUi();
  }
});

function appendChatMessage(role, text, isError = false) {
  const msgEl = document.createElement("div");
  msgEl.className = `chat-msg chat-msg-${role}${isError ? " chat-msg-error" : ""}`;
  msgEl.textContent = text;
  els.chatMessages.appendChild(msgEl);
  els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  return msgEl;
}

els.chatToggleBtn.addEventListener("click", () => {
  const willOpen = els.chatPanel.classList.contains("hidden");
  els.chatPanel.classList.toggle("hidden");
  if (willOpen) {
    els.chatInput.focus();
  }
});

els.chatCloseBtn.addEventListener("click", () => {
  els.chatPanel.classList.add("hidden");
});

els.chatForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = els.chatInput.value.trim();
  if (!message) return;

  appendChatMessage("user", message);
  els.chatInput.value = "";
  els.chatInput.disabled = true;
  els.chatSendBtn.disabled = true;
  const pendingEl = appendChatMessage("assistant", "Thinking...");

  try {
    const res = await apiFetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        history: state.chatHistory.slice(-6),
      }),
    });
    pendingEl.textContent = res.reply;
    state.chatHistory.push({ role: "user", content: message });
    state.chatHistory.push({ role: "assistant", content: res.reply });
  } catch (err) {
    pendingEl.classList.add("chat-msg-error");
    pendingEl.textContent = err.message;
  } finally {
    els.chatInput.disabled = false;
    els.chatSendBtn.disabled = false;
    els.chatInput.focus();
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  }
});

async function init() {
  setDefaultExpiryInput();
  try {
    await loadUsers();
    await refreshActiveTab();
  } catch (err) {
    els.feedLoading.classList.add("hidden");
    showNotice(els.findFeedback, `Failed to load initial data: ${err.message}`, "error");
  }

  state.pollTimer = setInterval(refreshActiveTab, 5000);
  state.countdownTimer = setInterval(tickCountdowns, 1000);
}

init();
