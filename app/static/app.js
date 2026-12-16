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
  initialFeedRendered: false,
  confirmingCancelIds: new Set(),
  statsCache: {
    meals_saved: 0,
    meals_recovered_from_no_shows: 0,
  },
};

const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)");

const els = {
  userSelect: document.getElementById("user-select"),
  userRoleNote: document.getElementById("user-role-note"),
  tabBtns: document.querySelectorAll(".tab-btn"),
  tabPanels: {
    find: document.getElementById("tab-find"),
    donate: document.getElementById("tab-donate"),
    impact: document.getElementById("tab-impact"),
  },
  stripDonateBtn: document.getElementById("strip-donate-btn"),
  stripMealsSaved: document.getElementById("strip-meals-saved"),
  stripListingsOpen: document.getElementById("strip-listings-open"),
  stripMealsRecovered: document.getElementById("strip-meals-recovered"),
  filterDiet: document.getElementById("filter-diet"),
  allergenFilters: document.getElementById("allergen-filters"),
  allergenUnknownNote: document.getElementById("allergen-unknown-note"),
  resetFiltersBtn: document.getElementById("reset-filters-btn"),
  findFeedback: document.getElementById("find-feedback"),
  feedLoading: document.getElementById("feed-loading"),
  feedEmpty: document.getElementById("feed-empty"),
  feedEmptyTitle: document.getElementById("feed-empty-title"),
  feedEmptyDesc: document.getElementById("feed-empty-desc"),
  emptyResetBtn: document.getElementById("empty-reset-btn"),
  emptyDonateBtn: document.getElementById("empty-donate-btn"),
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

function matchFoodPhoto(foodName) {
  const low = (foodName || "").toLowerCase();
  if (low.includes("biryani") || low.includes("pulao")) {
    return {
      src: "/static/images/biryani.jpg",
      alt: `Photo of ${foodName || "vegetable biryani"}`,
    };
  }
  if (low.includes("paneer") || low.includes("naan") || low.includes("curry") || low.includes("masala")) {
    return {
      src: "/static/images/paneer-naan.jpg",
      alt: `Photo of ${foodName || "paneer curry and naan"}`,
    };
  }
  if (low.includes("sandwich") || low.includes("wrap") || low.includes("bread") || low.includes("bun")) {
    return {
      src: "/static/images/sandwiches.jpg",
      alt: `Photo of ${foodName || "fresh vegetable sandwiches"}`,
    };
  }
  if (low.includes("thali") || low.includes("meal tray") || low.includes("chapati") || low.includes("roti")) {
    return {
      src: "/static/images/thali.jpg",
      alt: `Photo of ${foodName || "vegetarian thali meal"}`,
    };
  }
  if (low.includes("chicken") || low.includes("rice bowl") || low.includes("egg")) {
    return {
      src: "/static/images/rice-bowl.jpg",
      alt: `Photo of ${foodName || "rice bowl meal"}`,
    };
  }
  return {
    src: "/static/images/fallback.jpg",
    alt: `Photo of ${foodName || "fresh surplus food"}`,
  };
}

function formatIstShort(isoStr) {
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return isoStr;
  return (
    dt.toLocaleTimeString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
    }) + " IST"
  );
}

function toIstInputValue(dateObj) {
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
    return { text: "Expired", urgent: true, pulse: true, expired: true };
  }
  const hrs = Math.floor(diffSec / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  const secs = diffSec % 60;
  const pad = (n) => String(n).padStart(2, "0");
  if (hrs > 0) {
    return { text: `${hrs}h ${mins}m left`, urgent: false, pulse: false, expired: false };
  }
  return {
    text: `${pad(mins)}:${pad(secs)} left`,
    urgent: diffSec < 30 * 60,
    pulse: diffSec < 120,
    expired: false,
  };
}

function formatHoldCountdown(targetIso) {
  const diffSec = Math.floor((new Date(targetIso).getTime() - Date.now()) / 1000);
  if (diffSec <= 0) {
    return { text: "Hold ended", urgent: true, pulse: true, expired: true };
  }
  const mins = Math.floor(diffSec / 60);
  const secs = diffSec % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return {
    text: `Hold: ${pad(mins)}:${pad(secs)}`,
    urgent: diffSec < 120,
    pulse: diffSec < 120,
    expired: false,
  };
}

function animateNumber(el, targetVal) {
  const target = Number(targetVal) || 0;
  const start = Number(el.dataset.value || el.textContent || 0);
  el.dataset.value = String(target);
  if (REDUCED_MOTION.matches || start === target) {
    el.textContent = String(target);
    return;
  }
  const duration = 300;
  const startTime = performance.now();
  function step(now) {
    const t = Math.min(1, (now - startTime) / duration);
    const val = Math.round(start + (target - start) * t);
    el.textContent = String(val);
    if (t < 1) {
      requestAnimationFrame(step);
    }
  }
  requestAnimationFrame(step);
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
  els.userRoleNote.textContent = user.role === "donor" ? "Donor" : "Claimer";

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

function hasActiveFilters() {
  return Boolean(els.filterDiet.value) || getSelectedExcludedAllergens().length > 0;
}

function clearFilters() {
  els.filterDiet.value = "";
  els.allergenFilters.querySelectorAll('input[type="checkbox"]').forEach((box) => {
    box.checked = false;
  });
  refreshFeedAndHolds();
}

async function refreshStripSummary(openCount) {
  if (typeof openCount === "number") {
    els.stripListingsOpen.textContent = String(openCount);
  }
  try {
    const stats = await apiFetch("/stats");
    state.statsCache = stats;
    els.stripMealsSaved.textContent = String(stats.meals_saved);
    els.stripMealsRecovered.textContent = String(stats.meals_recovered_from_no_shows);
  } catch {
    // Keep last known strip values if stats call fails temporarily
  }
}

async function refreshFeedAndHolds() {
  const diet = els.filterDiet.value;
  const excluded = getSelectedExcludedAllergens();
  const filtered = hasActiveFilters();
  els.allergenUnknownNote.classList.toggle("hidden", excluded.length === 0);
  els.resetFiltersBtn.classList.toggle("hidden", !filtered);

  const params = new URLSearchParams();
  if (diet) params.set("diet", diet);
  if (excluded.length > 0) params.set("exclude_allergens", excluded.join(","));

  try {
    const listings = await apiFetch(`/listings?${params.toString()}`);
    state.listings = listings;
    els.feedLoading.classList.add("hidden");
    renderFeedInPlace();
    refreshStripSummary(listings.length);
  } catch (err) {
    els.feedLoading.classList.add("hidden");
    showNotice(els.findFeedback, err.message, "error");
  }

  const user = currentUser();
  if (user && user.role === "claimer") {
    try {
      const claims = await apiFetch(`/claims?claimer_id=${user.id}`);
      state.claims = claims;
      renderClaimerHoldsInPlace();
    } catch (err) {
      showNotice(els.findFeedback, err.message, "error");
    }
  }
}

function buildFoodCard(item, isClaimer, animateIndex) {
  const card = document.createElement("article");
  card.className = "food-card";
  card.dataset.listingId = String(item.id);

  if (!state.initialFeedRendered && animateIndex >= 0) {
    card.classList.add("card-enter");
    card.style.animationDelay = `${Math.min(animateIndex * 45, 200)}ms`;
  }

  const photo = matchFoodPhoto(item.food);
  const photoWrap = document.createElement("div");
  photoWrap.className = "card-photo-wrap";

  const img = document.createElement("img");
  img.className = "card-photo";
  img.src = photo.src;
  img.alt = photo.alt;
  img.loading = "lazy";

  const badge = document.createElement("span");
  badge.className = "expiry-badge";

  photoWrap.append(img, badge);
  card.appendChild(photoWrap);

  const body = document.createElement("div");
  body.className = "card-body";

  const titleEl = document.createElement("h3");
  titleEl.className = "listing-food";

  const meta = document.createElement("div");
  meta.className = "listing-meta";
  const locEl = document.createElement("span");
  locEl.className = "listing-loc";
  const untilEl = document.createElement("span");
  untilEl.className = "listing-until";
  meta.append(locEl, untilEl);

  const submeta = document.createElement("div");
  submeta.className = "listing-submeta";

  const meter = document.createElement("div");
  meter.className = "portions-meter";
  meter.innerHTML = `
    <div class="portions-header">
      <span class="portions-left-text"></span>
      <span class="muted-note portions-total-text"></span>
    </div>
    <div class="portions-track" aria-hidden="true">
      <div class="portions-fill"></div>
    </div>
  `;

  const bar = document.createElement("div");
  bar.className = "reserve-bar";

  body.append(titleEl, meta, submeta, meter, bar);
  card.appendChild(body);

  updateFoodCard(card, item, isClaimer);
  return card;
}

function updateFoodCard(card, item, isClaimer) {
  const badge = card.querySelector(".expiry-badge");
  const titleEl = card.querySelector(".listing-food");
  const locEl = card.querySelector(".listing-loc");
  const untilEl = card.querySelector(".listing-until");
  const submeta = card.querySelector(".listing-submeta");
  const leftText = card.querySelector(".portions-left-text");
  const totalText = card.querySelector(".portions-total-text");
  const fillEl = card.querySelector(".portions-fill");
  const bar = card.querySelector(".reserve-bar");

  if (titleEl.textContent !== item.food) {
    titleEl.textContent = item.food;
  }

  const cd = formatCountdown(item.expires_at);
  badge.setAttribute("data-expires-at", item.expires_at);
  badge.textContent = cd.text;
  badge.className = `expiry-badge${cd.urgent ? " badge-urgent" : ""}${cd.pulse ? " urgent-pulse" : ""}`;

  const locText = `Pickup: ${item.location}`;
  if (locEl.textContent !== locText) {
    locEl.textContent = locText;
  }
  const untilText = `Good until ${formatIstShort(item.expires_at)}`;
  if (untilEl.textContent !== untilText) {
    untilEl.textContent = untilText;
  }

  const allergenText = item.allergens_unknown
    ? "Allergens: unknown"
    : item.allergens && item.allergens.length > 0
    ? `Allergens: ${item.allergens.join(", ")}`
    : "Allergens: none";
  const subText = `${item.diet.toUpperCase()} | ${allergenText} | ${item.donor_name || "Donor"}`;
  if (submeta.textContent !== subText) {
    submeta.textContent = subText;
  }

  const leftStr = `${item.remaining} left`;
  const totalStr = `of ${item.total} portions`;
  if (leftText.textContent !== leftStr) leftText.textContent = leftStr;
  if (totalText.textContent !== totalStr) totalText.textContent = totalStr;
  const pct = Math.max(4, Math.min(100, Math.round((item.remaining / item.total) * 100)));
  fillEl.style.width = `${pct}%`;

  const currentMode = bar.dataset.mode || "";
  const targetMode = isClaimer ? "claimer" : "donor";
  if (currentMode !== targetMode) {
    bar.innerHTML = "";
    bar.dataset.mode = targetMode;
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

      bar.append(qtyInput, btn);
    } else {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "Switch to a claimer user to reserve portions.";
      bar.appendChild(note);
    }
  } else if (isClaimer) {
    const qtyInput = bar.querySelector(".qty-input");
    if (qtyInput) {
      qtyInput.max = String(item.remaining);
      if (Number(qtyInput.value) > item.remaining) {
        qtyInput.value = String(Math.max(1, item.remaining));
      }
    }
  }
}

function renderFeedInPlace() {
  const user = currentUser();
  const isClaimer = Boolean(user && user.role === "claimer");

  if (state.listings.length === 0) {
    els.feedList.innerHTML = "";
    const filtered = hasActiveFilters();
    els.feedEmptyTitle.textContent = filtered
      ? "No meals match your filters"
      : "No surplus food listed right now";
    els.feedEmptyDesc.textContent = filtered
      ? "Try clearing your diet or allergen filters to see all available food on campus."
      : "Campus kitchens post surplus meals before closing. Check back shortly or post extra food.";
    els.emptyResetBtn.classList.toggle("hidden", !filtered);
    els.feedEmpty.classList.remove("hidden");
    state.initialFeedRendered = true;
    return;
  }
  els.feedEmpty.classList.add("hidden");

  const existingById = new Map();
  for (const child of Array.from(els.feedList.children)) {
    existingById.set(Number(child.dataset.listingId), child);
  }

  const activeIds = new Set(state.listings.map((item) => item.id));
  for (const [id, node] of existingById.entries()) {
    if (!activeIds.has(id)) {
      node.remove();
      existingById.delete(id);
    }
  }

  state.listings.forEach((item, idx) => {
    let card = existingById.get(item.id);
    if (card) {
      updateFoodCard(card, item, isClaimer);
    } else {
      card = buildFoodCard(item, isClaimer, idx);
    }

    const currentAtIdx = els.feedList.children[idx];
    if (currentAtIdx !== card) {
      els.feedList.insertBefore(card, currentAtIdx || null);
    }
  });

  state.initialFeedRendered = true;
}

function buildCouponCard(claim) {
  const card = document.createElement("div");
  card.className = "coupon-ticket";
  card.dataset.claimId = String(claim.id);

  const main = document.createElement("div");
  main.className = "coupon-main";

  const title = document.createElement("h3");
  title.className = "listing-food";

  const meta = document.createElement("div");
  meta.className = "listing-meta";
  const locEl = document.createElement("span");
  const statusEl = document.createElement("span");
  const holdEl = document.createElement("span");
  meta.append(locEl, statusEl, holdEl);

  const actions = document.createElement("div");
  actions.className = "coupon-actions";

  const cancelBtn = document.createElement("button");
  cancelBtn.type = "button";
  cancelBtn.className = "btn btn-secondary btn-small cancel-init-btn";
  cancelBtn.textContent = "Cancel reservation";
  cancelBtn.addEventListener("click", () => {
    state.confirmingCancelIds.add(claim.id);
    updateCouponCard(card, state.claims.find((c) => c.id === claim.id) || claim);
  });

  const confirmBox = document.createElement("div");
  confirmBox.className = "cancel-confirm-box hidden";
  confirmBox.innerHTML = `
    <p class="cancel-confirm-text">Cancel this reservation and return portions to the feed?</p>
    <div class="cancel-confirm-btns">
      <button type="button" class="btn btn-danger btn-small confirm-cancel-yes">Yes, cancel</button>
      <button type="button" class="btn btn-secondary btn-small confirm-cancel-no">Keep reservation</button>
    </div>
  `;

  confirmBox.querySelector(".confirm-cancel-yes").addEventListener("click", async (e) => {
    const yesBtn = e.currentTarget;
    await handleCancelClaim(claim.id, yesBtn);
  });

  confirmBox.querySelector(".confirm-cancel-no").addEventListener("click", () => {
    state.confirmingCancelIds.delete(claim.id);
    updateCouponCard(card, state.claims.find((c) => c.id === claim.id) || claim);
  });

  actions.append(cancelBtn, confirmBox);
  main.append(title, meta, actions);

  const stub = document.createElement("div");
  stub.className = "coupon-stub";
  stub.innerHTML = `
    <span class="coupon-stub-label">Pickup coupon</span>
    <span class="coupon-stub-code">${escapeHtml(claim.pickup_code)}</span>
    <span class="coupon-stub-note"></span>
  `;

  card.append(main, stub);
  updateCouponCard(card, claim);
  return card;
}

function updateCouponCard(card, claim) {
  const title = card.querySelector(".listing-food");
  const metaSpans = card.querySelectorAll(".listing-meta > span");
  const [locEl, statusEl, holdEl] = metaSpans;
  const actions = card.querySelector(".coupon-actions");
  const cancelBtn = card.querySelector(".cancel-init-btn");
  const confirmBox = card.querySelector(".cancel-confirm-box");
  const stubNote = card.querySelector(".coupon-stub-note");

  card.classList.toggle("coupon-inactive", claim.status !== "reserved");

  title.textContent = `${claim.food} (${claim.qty} portions)`;
  locEl.textContent = `Pickup: ${claim.location}`;
  statusEl.textContent = `Status: ${claim.status}`;

  if (claim.status === "reserved") {
    const hc = formatHoldCountdown(claim.hold_until);
    holdEl.setAttribute("data-hold-until", claim.hold_until);
    holdEl.textContent = hc.text;
    holdEl.className = `${hc.urgent ? "urgent-text" : ""}${hc.pulse ? " urgent-pulse" : ""}`;
    holdEl.classList.remove("hidden");

    actions.classList.remove("hidden");
    const confirming = state.confirmingCancelIds.has(claim.id);
    cancelBtn.classList.toggle("hidden", confirming);
    confirmBox.classList.toggle("hidden", !confirming);
    stubNote.textContent = "Show code at pickup";
  } else {
    state.confirmingCancelIds.delete(claim.id);
    holdEl.removeAttribute("data-hold-until");
    holdEl.textContent = "";
    holdEl.className = "hidden";
    actions.classList.add("hidden");
    stubNote.textContent = claim.status.charAt(0).toUpperCase() + claim.status.slice(1);
  }
}

function renderClaimerHoldsInPlace() {
  if (state.claims.length === 0) {
    els.holdsList.innerHTML = "";
    els.holdsEmpty.classList.remove("hidden");
    return;
  }
  els.holdsEmpty.classList.add("hidden");

  const existingById = new Map();
  for (const child of Array.from(els.holdsList.children)) {
    existingById.set(Number(child.dataset.claimId), child);
  }

  const activeIds = new Set(state.claims.map((c) => c.id));
  for (const [id, node] of existingById.entries()) {
    if (!activeIds.has(id)) {
      state.confirmingCancelIds.delete(id);
      node.remove();
      existingById.delete(id);
    }
  }

  state.claims.forEach((claim, idx) => {
    let card = existingById.get(claim.id);
    if (card) {
      updateCouponCard(card, claim);
    } else {
      card = buildCouponCard(claim);
    }
    const currentAtIdx = els.holdsList.children[idx];
    if (currentAtIdx !== card) {
      els.holdsList.insertBefore(card, currentAtIdx || null);
    }
  });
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

async function handleCancelClaim(claimId, confirmBtn) {
  const user = currentUser();
  if (!user || user.role !== "claimer") {
    showNotice(els.findFeedback, "Select the claimer user first.", "error");
    return;
  }

  confirmBtn.disabled = true;
  clearNotice(els.findFeedback);
  try {
    const cancelled = await apiFetch(`/claims/${claimId}/cancel`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claimer_id: user.id }),
    });
    state.confirmingCancelIds.delete(claimId);
    showNotice(
      els.findFeedback,
      `Cancelled reservation for ${cancelled.qty} portions of ${cancelled.food}. Portions returned to the feed.`,
      "info"
    );
    await refreshFeedAndHolds();
  } catch (err) {
    state.confirmingCancelIds.delete(claimId);
    showNotice(els.findFeedback, err.message, "error");
    await refreshFeedAndHolds();
  } finally {
    confirmBtn.disabled = false;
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
      li.className = "donor-claim-item";
      let holdHtml = "";
      if (c.status === "reserved") {
        const hc = formatHoldCountdown(c.hold_until);
        holdHtml = `<span class="${hc.urgent ? "urgent-text" : ""}${hc.pulse ? " urgent-pulse" : ""}" data-hold-until="${escapeHtml(c.hold_until)}">${hc.text}</span>`;
      }
      li.innerHTML = `
        <div class="listing-meta">
          <strong>${escapeHtml(c.food)} - ${c.qty} portions</strong>
          <span>Status: <strong>${escapeHtml(c.status)}</strong></span>
        </div>
        <div class="listing-submeta">
          Claimer: ${escapeHtml(c.claimer_name)} ${holdHtml ? " | " + holdHtml : ""}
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
    state.statsCache = stats;
    els.statsLoading.classList.add("hidden");
    clearNotice(els.statsFeedback);
    animateNumber(els.statMealsSaved, stats.meals_saved);
    animateNumber(els.statMealsRecovered, stats.meals_recovered_from_no_shows);

    els.topDonorsList.innerHTML = "";
    if (!stats.top_donors || stats.top_donors.length === 0) {
      els.topDonorsEmpty.classList.remove("hidden");
      return;
    }
    els.topDonorsEmpty.classList.add("hidden");

    const maxMeals = Math.max(1, ...stats.top_donors.map((d) => d.meals_saved));
    for (const d of stats.top_donors) {
      const pct = d.meals_saved > 0 ? Math.max(4, Math.round((d.meals_saved / maxMeals) * 100)) : 0;
      const row = document.createElement("div");
      row.className = "bar-row";
      row.innerHTML = `
        <div class="bar-header">
          <span class="bar-name">${escapeHtml(d.name)}</span>
          <span class="bar-count">${d.meals_saved} meals saved</span>
        </div>
        <div class="bar-track" aria-hidden="true">
          <div class="bar-fill" style="width: ${pct}%"></div>
        </div>
      `;
      els.topDonorsList.appendChild(row);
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
    el.textContent = cd.text;
    if (el.classList.contains("expiry-badge")) {
      el.classList.toggle("badge-urgent", cd.urgent);
    } else {
      el.classList.toggle("urgent-text", cd.urgent);
    }
    el.classList.toggle("urgent-pulse", cd.pulse);
    if (cd.expired) expiredNow = true;
  });
  document.querySelectorAll("[data-hold-until]").forEach((el) => {
    const iso = el.getAttribute("data-hold-until");
    const hc = formatHoldCountdown(iso);
    el.textContent = hc.text;
    el.classList.toggle("urgent-text", hc.urgent);
    el.classList.toggle("urgent-pulse", hc.pulse);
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

els.stripDonateBtn.addEventListener("click", () => switchTab("donate"));
els.emptyDonateBtn.addEventListener("click", () => switchTab("donate"));
els.resetFiltersBtn.addEventListener("click", clearFilters);
els.emptyResetBtn.addEventListener("click", clearFilters);

els.userSelect.addEventListener("change", () => {
  state.currentUserId = Number(els.userSelect.value);
  localStorage.setItem("secondserve_user_id", String(state.currentUserId));
  state.confirmingCancelIds.clear();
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
