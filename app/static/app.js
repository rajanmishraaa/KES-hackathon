const state = {
  users: [],
  currentUserId: null,
  activeTab: "find",
  listings: [],
  claims: [],
  donorClaims: [],
  dietFilter: "",
  pollTimer: null,
  countdownTimer: null,
  expiryRefreshPending: false,
  chatHistory: [],
  initialFeedRendered: false,
  confirmingCancelIds: new Set(),
  feedbackDrafts: new Map(),
  activeProfileDonorId: null,
  postIncludedItems: [],
  nutritionSource: null,
  detailListingId: null,
  detailListingData: null,
  detailSavedScrollY: 0,
  detailHistoryPushed: false,
  previewObjectUrl: null,
};

const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)");

const els = {
  confettiLayer: document.getElementById("confetti-layer"),
  siteHeader: document.querySelector(".site-header"),
  headerSpacer: document.getElementById("header-spacer"),
  bannerShell: document.getElementById("banner-shell"),
  headBanner: document.getElementById("head-banner"),
  bannerContent: document.getElementById("banner-content"),
  userSelect: document.getElementById("user-select"),
  userRoleNote: document.getElementById("user-role-note"),
  tabBtns: document.querySelectorAll(".tab-btn"),
  tabPanels: {
    find: document.getElementById("tab-find"),
    reservations: document.getElementById("tab-reservations"),
    impact: document.getElementById("tab-impact"),
    "donor-dashboard": document.getElementById("tab-donor-dashboard"),
    "donor-post": document.getElementById("tab-donor-post"),
    "donor-verify": document.getElementById("tab-donor-verify"),
  },
  bannerPhoto: document.getElementById("banner-photo"),
  bannerEyebrow: document.getElementById("banner-eyebrow"),
  bannerQuote: document.getElementById("banner-quote"),
  bannerSubtext: document.getElementById("banner-subtext"),
  bannerCtaBtn: document.getElementById("banner-cta-btn"),
  reserveCelebration: document.getElementById("reserve-celebration"),
  celebrationTitle: document.getElementById("celebration-title"),
  celebrationDesc: document.getElementById("celebration-desc"),
  celebrationCode: document.getElementById("celebration-code"),
  celebrationViewBtn: document.getElementById("celebration-view-btn"),
  switchVeg: document.getElementById("switch-veg"),
  switchNonVeg: document.getElementById("switch-nonveg"),
  allergenFilters: document.getElementById("allergen-filters"),
  allergenUnknownNote: document.getElementById("allergen-unknown-note"),
  resetFiltersBtn: document.getElementById("reset-filters-btn"),
  findFeedback: document.getElementById("find-feedback"),
  feedLoading: document.getElementById("feed-loading"),
  feedEmpty: document.getElementById("feed-empty"),
  feedEmptyTitle: document.getElementById("feed-empty-title"),
  feedEmptyDesc: document.getElementById("feed-empty-desc"),
  emptyResetBtn: document.getElementById("empty-reset-btn"),
  emptyReservationsBtn: document.getElementById("empty-reservations-btn"),
  endingSoonSection: document.getElementById("ending-soon-section"),
  endingSoonList: document.getElementById("ending-soon-list"),
  allFoodSection: document.getElementById("all-food-section"),
  feedList: document.getElementById("feed-list"),
  reservationsFeedback: document.getElementById("reservations-feedback"),
  holdsEmpty: document.getElementById("holds-empty"),
  emptyFindFoodBtn: document.getElementById("empty-find-food-btn"),
  holdsList: document.getElementById("holds-list"),
  statsFeedback: document.getElementById("stats-feedback"),
  statsLoading: document.getElementById("stats-loading"),
  statMealsSaved: document.getElementById("stat-meals-saved"),
  statMealsRecovered: document.getElementById("stat-meals-recovered"),
  topDonorsEmpty: document.getElementById("top-donors-empty"),
  topDonorsList: document.getElementById("top-donors-list"),
  donorDashboardTitle: document.getElementById("donor-dashboard-title"),
  donorGotoPostBtn: document.getElementById("donor-goto-post-btn"),
  donorEmptyPostBtn: document.getElementById("donor-empty-post-btn"),
  donorDashFeedback: document.getElementById("donor-dash-feedback"),
  donorStatOpen: document.getElementById("donor-stat-open"),
  donorStatReserved: document.getElementById("donor-stat-reserved"),
  donorStatCollected: document.getElementById("donor-stat-collected"),
  donorStatReturned: document.getElementById("donor-stat-returned"),
  donorProfListings: document.getElementById("donor-prof-listings"),
  donorProfListed: document.getElementById("donor-prof-listed"),
  donorProfGiven: document.getElementById("donor-prof-given"),
  donorProfRating: document.getElementById("donor-prof-rating"),
  donorProfCount: document.getElementById("donor-prof-count"),
  donorProfCommentsEmpty: document.getElementById("donor-prof-comments-empty"),
  donorProfCommentsList: document.getElementById("donor-prof-comments-list"),
  donorListingsEmpty: document.getElementById("donor-listings-empty"),
  donorListingsTableWrap: document.getElementById("donor-listings-table-wrap"),
  donorListingsTbody: document.getElementById("donor-listings-tbody"),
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
  postItemInput: document.getElementById("post-item-input"),
  postItemAddBtn: document.getElementById("post-item-add-btn"),
  thaliSuggestionsWrap: document.getElementById("thali-suggestions-wrap"),
  thaliSuggestionsChips: document.getElementById("thali-suggestions-chips"),
  postItemsList: document.getElementById("post-items-list"),
  dairyAllergenPrompt: document.getElementById("dairy-allergen-prompt"),
  dairyAllergenAddBtn: document.getElementById("dairy-allergen-add-btn"),
  estimateNutritionBtn: document.getElementById("estimate-nutrition-btn"),
  clearNutritionBtn: document.getElementById("clear-nutrition-btn"),
  estimateNutritionStatus: document.getElementById("estimate-nutrition-status"),
  nutritionFeedback: document.getElementById("nutrition-feedback"),
  postCalories: document.getElementById("post-calories"),
  postProtein: document.getElementById("post-protein"),
  postCarbs: document.getElementById("post-carbs"),
  postFat: document.getElementById("post-fat"),
  postPhoto: document.getElementById("post-photo"),
  postPhotoPreviewWrap: document.getElementById("post-photo-preview-wrap"),
  postPhotoPreview: document.getElementById("post-photo-preview"),
  postPhotoRemove: document.getElementById("post-photo-remove"),
  postListingBtn: document.getElementById("post-listing-btn"),
  postFeedback: document.getElementById("post-feedback"),
  verifyForm: document.getElementById("verify-form"),
  verifyCode: document.getElementById("verify-code"),
  verifyBtn: document.getElementById("verify-btn"),
  verifyFeedback: document.getElementById("verify-feedback"),
  donorClaimsEmpty: document.getElementById("donor-claims-empty"),
  donorClaimsList: document.getElementById("donor-claims-list"),
  foodDetailOverlay: document.getElementById("food-detail-overlay"),
  detailCloseBtn: document.getElementById("detail-close-btn"),
  detailPhoto: document.getElementById("detail-photo"),
  detailDietBadge: document.getElementById("detail-diet-badge"),
  detailExpiryBadge: document.getElementById("detail-expiry-badge"),
  detailIllustrativeNote: document.getElementById("detail-illustrative-note"),
  detailDirectionsLink: document.getElementById("detail-directions-link"),
  detailShareLink: document.getElementById("detail-share-link"),
  detailFoodTitle: document.getElementById("detail-food-title"),
  detailDonorBtn: document.getElementById("detail-donor-btn"),
  detailDonorRating: document.getElementById("detail-donor-rating"),
  detailStatusNotice: document.getElementById("detail-status-notice"),
  detailClaimSuccess: document.getElementById("detail-claim-success"),
  detailClaimTitle: document.getElementById("detail-claim-title"),
  detailClaimDesc: document.getElementById("detail-claim-desc"),
  detailClaimHold: document.getElementById("detail-claim-hold"),
  detailPickupCode: document.getElementById("detail-pickup-code"),
  detailViewResBtn: document.getElementById("detail-view-res-btn"),
  detailLocation: document.getElementById("detail-location"),
  detailUntil: document.getElementById("detail-until"),
  detailCountdown: document.getElementById("detail-countdown"),
  detailDietText: document.getElementById("detail-diet-text"),
  detailAllergens: document.getElementById("detail-allergens"),
  detailPortionsLeft: document.getElementById("detail-portions-left"),
  detailPortionsTotal: document.getElementById("detail-portions-total"),
  detailPortionsFill: document.getElementById("detail-portions-fill"),
  detailIncludedEmpty: document.getElementById("detail-included-empty"),
  detailIncludedList: document.getElementById("detail-included-list"),
  detailNutritionSource: document.getElementById("detail-nutrition-source"),
  detailNutritionEmpty: document.getElementById("detail-nutrition-empty"),
  detailNutritionGrid: document.getElementById("detail-nutrition-grid"),
  detailCalories: document.getElementById("detail-calories"),
  detailProtein: document.getElementById("detail-protein"),
  detailCarbs: document.getElementById("detail-carbs"),
  detailFat: document.getElementById("detail-fat"),
  detailReserveBar: document.getElementById("detail-reserve-bar"),
  detailQtyInput: document.getElementById("detail-qty-input"),
  detailReserveBtn: document.getElementById("detail-reserve-btn"),
  donorProfileModal: document.getElementById("donor-profile-modal"),
  donorProfileClose: document.getElementById("donor-profile-close"),
  modalDonorName: document.getElementById("modal-donor-name"),
  modalDonorFeedback: document.getElementById("modal-donor-feedback"),
  modalDonorLoading: document.getElementById("modal-donor-loading"),
  modalDonorBody: document.getElementById("modal-donor-body"),
  modalProfListings: document.getElementById("modal-prof-listings"),
  modalProfListed: document.getElementById("modal-prof-listed"),
  modalProfGiven: document.getElementById("modal-prof-given"),
  modalProfRating: document.getElementById("modal-prof-rating"),
  modalProfCount: document.getElementById("modal-prof-count"),
  modalProfCommentsEmpty: document.getElementById("modal-prof-comments-empty"),
  modalProfCommentsList: document.getElementById("modal-prof-comments-list"),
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

function normalizeFoodQuery(foodName) {
  let s = (foodName || "").toLowerCase().replace(/[^a-z0-9\s]/g, " ");
  s = s.replace(/\s+/g, " ").trim();
  const replacements = [
    [/\bbiriyani(s)?\b/g, "biryani"],
    [/\bbiryanis\b/g, "biryani"],
    [/\bpulav(s)?\b/g, "pulao"],
    [/\bpilaf(s)?\b/g, "pulao"],
    [/\bsandwiches\b/g, "sandwich"],
    [/\btoasties\b/g, "sandwich"],
    [/\bpaninis\b/g, "sandwich"],
    [/\bsamosas\b/g, "samosa"],
    [/\bthalis\b/g, "thali"],
    [/\bchapathi(s)?\b/g, "chapati"],
    [/\bchapatis\b/g, "chapati"],
    [/\brotis\b/g, "roti"],
    [/\bnaans\b/g, "naan"],
    [/\bfruits\b/g, "fruit"],
    [/\boats\b/g, "oat"],
    [/\bparathas\b/g, "paratha"],
    [/\bparottas\b/g, "paratha"],
    [/\baalu\b/g, "aloo"],
    [/\balu\b/g, "aloo"],
    [/\bvadapav\b/g, "vada pav"],
    [/\bwada\s*pav\b/g, "vada pav"],
    [/\bpavbhaji\b/g, "pav bhaji"],
    [/\bidlis\b/g, "idli"],
    [/\bidly\b/g, "idli"],
    [/\bsambhar\b/g, "sambar"],
    [/\bdosas\b/g, "dosa"],
    [/\bdosai\b/g, "dosa"],
    [/\bburgers\b/g, "burger"],
    [/\bpizzas\b/g, "pizza"],
    [/\bnoodles\b/g, "noodle"],
    [/\bdaal\b/g, "dal"],
    [/\bdhal\b/g, "dal"],
    [/\bchawal\b/g, "chawal"],
    [/\bpohe\b/g, "poha"],
    [/\buppuma\b/g, "upma"],
    [/\bchhole\b/g, "chole"],
    [/\bbhatura\b/g, "bhature"],
    [/\bbhaturas\b/g, "bhature"],
    [/\bmissal\b/g, "misal"],
    [/\bmisalpav\b/g, "misal pav"],
    [/\bkhaman\b/g, "dhokla"],
    [/\bgulabjamun\b/g, "gulab jamun"],
    [/\bmurgh\b/g, "chicken"],
    [/\bsabji\b/g, "sabzi"],
    [/\bchai\b/g, "tea"],
  ];
  for (const [pat, rep] of replacements) {
    s = s.replace(pat, rep);
  }
  return s;
}

function matchFoodPhoto(foodName, diet) {
  const q = normalizeFoodQuery(foodName);
  const lowDiet = (diet || "").trim().toLowerCase();
  const isVegOnly = lowDiet === "veg" || lowDiet === "vegan";

  // Most specific matches first; veg/vegan listings never show meat photos
  if (!isVegOnly) {
    if (q.includes("chicken") && q.includes("biryani")) {
      return {
        src: "/static/images/chicken-biryani.jpg",
        alt: `Illustrative photo of ${foodName || "chicken biryani"}`,
      };
    }
    if (q.includes("chicken") && (q.includes("curry") || q.includes("masala") || q.includes("gravy"))) {
      return {
        src: "/static/images/chicken-curry.jpg",
        alt: `Illustrative photo of ${foodName || "chicken curry"}`,
      };
    }
    if (q.includes("chicken") && (q.includes("rice bowl") || q.includes("bowl") || q.includes("rice"))) {
      return {
        src: "/static/images/rice-bowl.jpg",
        alt: `Illustrative photo of ${foodName || "chicken rice bowl"}`,
      };
    }
    if (q.includes("chicken") || (q.includes("egg") && q.includes("bowl"))) {
      return {
        src: "/static/images/rice-bowl.jpg",
        alt: `Illustrative photo of ${foodName || "chicken meal"}`,
      };
    }
  }

  if (q.includes("biryani")) {
    return { src: "/static/images/biryani.jpg", alt: `Illustrative photo of ${foodName || "veg biryani"}` };
  }
  if (q.includes("vada pav")) {
    return { src: "/static/images/vada-pav.jpg", alt: `Illustrative photo of ${foodName || "Mumbai vada pav"}` };
  }
  if (q.includes("pav bhaji")) {
    return { src: "/static/images/pav-bhaji.jpg", alt: `Illustrative photo of ${foodName || "pav bhaji"}` };
  }
  if (q.includes("misal")) {
    return { src: "/static/images/misal-pav.jpg", alt: `Illustrative photo of ${foodName || "misal pav"}` };
  }
  if (q.includes("idli")) {
    return { src: "/static/images/idli.jpg", alt: `Illustrative photo of ${foodName || "idli sambar"}` };
  }
  if (q.includes("dosa")) {
    return { src: "/static/images/dosa.jpg", alt: `Illustrative photo of ${foodName || "masala dosa"}` };
  }
  if (q.includes("poha")) {
    return { src: "/static/images/poha.jpg", alt: `Illustrative photo of ${foodName || "kanda poha"}` };
  }
  if (q.includes("upma")) {
    return { src: "/static/images/upma.jpg", alt: `Illustrative photo of ${foodName || "rava upma"}` };
  }
  if (q.includes("chole") || q.includes("bhature")) {
    return { src: "/static/images/chole-bhature.jpg", alt: `Illustrative photo of ${foodName || "chole bhature"}` };
  }
  if (q.includes("rajma")) {
    return { src: "/static/images/rajma-chawal.jpg", alt: `Illustrative photo of ${foodName || "rajma chawal"}` };
  }
  if (q.includes("dal") && (q.includes("rice") || q.includes("chawal") || q.includes("khichdi"))) {
    return { src: "/static/images/dal-rice.jpg", alt: `Illustrative photo of ${foodName || "dal rice"}` };
  }
  if (q.includes("pulao")) {
    return { src: "/static/images/pulao.jpg", alt: `Illustrative photo of ${foodName || "veg pulao"}` };
  }
  if (q.includes("paratha")) {
    return { src: "/static/images/aloo-paratha.jpg", alt: `Illustrative photo of ${foodName || "aloo paratha"}` };
  }
  if (q.includes("dhokla")) {
    return { src: "/static/images/dhokla.jpg", alt: `Illustrative photo of ${foodName || "khaman dhokla"}` };
  }
  if (q.includes("gulab jamun")) {
    return { src: "/static/images/gulab-jamun.jpg", alt: `Illustrative photo of ${foodName || "gulab jamun"}` };
  }
  if (q.includes("pizza")) {
    return { src: "/static/images/pizza.jpg", alt: `Illustrative photo of ${foodName || "margherita pizza"}` };
  }
  if (q.includes("burger")) {
    return { src: "/static/images/burger.jpg", alt: `Illustrative photo of ${foodName || "burger"}` };
  }
  if (q.includes("noodle") || q.includes("chowmein") || q.includes("hakka")) {
    return { src: "/static/images/noodles.jpg", alt: `Illustrative photo of ${foodName || "hakka noodles"}` };
  }
  if (q.includes("cake") || q.includes("brownie") || q.includes("pastry") || q.includes("muffin")) {
    return { src: "/static/images/cake.jpg", alt: `Illustrative photo of ${foodName || "cake"}` };
  }
  if (q.includes("samosa")) {
    return { src: "/static/images/samosa.jpg", alt: `Illustrative photo of ${foodName || "samosa"}` };
  }
  if (q.includes("paneer") || q.includes("butter masala") || q.includes("naan")) {
    return { src: "/static/images/paneer-naan.jpg", alt: `Illustrative photo of ${foodName || "paneer and naan"}` };
  }
  if (q.includes("sandwich")) {
    return { src: "/static/images/sandwiches.jpg", alt: `Illustrative photo of ${foodName || "vegetable sandwiches"}` };
  }
  if (q.includes("thali") || q.includes("meal tray")) {
    return { src: "/static/images/thali.jpg", alt: `Illustrative photo of ${foodName || "vegetarian thali"}` };
  }
  if (q.includes("fruit") || q.includes("oat")) {
    return { src: "/static/images/fruit.jpg", alt: `Illustrative photo of ${foodName || "fruit and oat cups"}` };
  }

  // Neutral covered food container fallback (never an unrelated dish)
  return {
    src: "/static/images/fallback.jpg",
    alt: `Illustrative photo of covered food containers for ${foodName || "surplus food"}`,
  };
}

function buildMapsDirectionsUrl(location) {
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent((location || "").trim())}`;
}

function buildWhatsAppShareUrl(item) {
  const appUrl = window.location.href.split("#")[0];
  const msg =
    `Surplus food on SecondServe: ${item.food} (${item.remaining} portions left) at ${item.location}, ` +
    `good until ${formatIstShort(item.expires_at)}. ${appUrl}`;
  return `https://wa.me/?text=${encodeURIComponent(msg)}`;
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
  const duration = 360;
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

function launchCelebrationConfetti() {
  if (REDUCED_MOTION.matches) return;
  const colors = ["#166534", "#22c55e", "#ea580c", "#f59e0b", "#fde047"];
  const count = 28;
  for (let i = 0; i < count; i += 1) {
    const piece = document.createElement("span");
    piece.className = "confetti-piece";
    piece.style.left = `${20 + Math.random() * 60}vw`;
    piece.style.top = `${15 + Math.random() * 20}vh`;
    piece.style.backgroundColor = colors[i % colors.length];
    piece.style.setProperty("--dx", `${Math.round((Math.random() - 0.5) * 280)}px`);
    piece.style.setProperty("--dy", `${Math.round(160 + Math.random() * 240)}px`);
    piece.style.setProperty("--rot", `${Math.round((Math.random() - 0.5) * 720)}deg`);
    els.confettiLayer.appendChild(piece);
    setTimeout(() => piece.remove(), 1200);
  }
}

function setupScrollReveals() {
  const items = document.querySelectorAll(".reveal-on-scroll");
  if (REDUCED_MOTION.matches || !("IntersectionObserver" in window)) {
    items.forEach((el) => el.classList.add("is-visible"));
    return;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
        }
      }
    },
    { threshold: 0.08 }
  );
  items.forEach((el) => observer.observe(el));
}

function triggerVisiblePanelReveals(panel) {
  if (!panel) return;
  panel.querySelectorAll(".reveal-on-scroll").forEach((el) => {
    el.classList.add("is-visible");
  });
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
  syncRoleEnvironment(true);
}

function syncRoleEnvironment(forceDefaultTab = false) {
  const user = currentUser();
  if (!user) return;
  const isDonor = user.role === "donor";
  els.userRoleNote.textContent = isDonor ? "Donor" : "Claimer";

  for (const btn of els.tabBtns) {
    btn.classList.toggle("hidden", btn.dataset.role !== user.role);
  }

  if (isDonor) {
    els.bannerPhoto.src = "/static/images/hero-donor.jpg";
    els.bannerPhoto.alt = "Sunlit commercial kitchen counter ready for surplus portioning";
    els.bannerEyebrow.textContent = "Donor kitchen & store portal";
    els.bannerQuote.textContent = "What's extra for you is lunch for someone.";
    els.bannerSubtext.textContent =
      "Share leftover trays or boxes in seconds and verify pickup coupons right at the counter.";
    els.bannerCtaBtn.textContent = "Post food";
  } else {
    els.bannerPhoto.src = "/static/images/hero-claimer.jpg";
    els.bannerPhoto.alt = "Warm sunlit restaurant and community dining spread";
    els.bannerEyebrow.textContent = "Community surplus rescue";
    els.bannerQuote.textContent = "Good food deserves a plate, not a bin.";
    els.bannerSubtext.textContent =
      "Fresh extra meals from local restaurants, bakeries, offices, and events, ready to reserve before closing.";
    els.bannerCtaBtn.textContent = "Find food";
  }

  const allowedClaimer = ["find", "reservations", "impact"];
  const allowedDonor = ["donor-dashboard", "donor-post", "donor-verify"];
  const allowed = isDonor ? allowedDonor : allowedClaimer;

  if (forceDefaultTab || !allowed.includes(state.activeTab)) {
    switchTab(isDonor ? "donor-dashboard" : "find");
  } else {
    refreshActiveTab();
  }
}

function getSelectedExcludedAllergens() {
  const boxes = els.allergenFilters.querySelectorAll('input[type="checkbox"]:checked');
  return Array.from(boxes).map((b) => b.value);
}

function hasActiveFilters() {
  return Boolean(state.dietFilter) || getSelectedExcludedAllergens().length > 0;
}

function clearFilters() {
  state.dietFilter = "";
  if (els.switchVeg) els.switchVeg.checked = false;
  if (els.switchNonVeg) els.switchNonVeg.checked = false;
  els.allergenFilters.querySelectorAll('input[type="checkbox"]').forEach((box) => {
    box.checked = false;
  });
  refreshFeed();
}

function handleDietSwitchChange(type, isChecked) {
  if (isChecked) {
    state.dietFilter = type;
    if (type === "veg" && els.switchNonVeg) els.switchNonVeg.checked = false;
    if (type === "non-veg" && els.switchVeg) els.switchVeg.checked = false;
  } else if (state.dietFilter === type) {
    state.dietFilter = "";
  }
  refreshFeed();
}

async function refreshFeed() {
  const diet = state.dietFilter;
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
    renderClaimerFeedSections();
    await refreshOpenDetailListing();
  } catch (err) {
    els.feedLoading.classList.add("hidden");
    showNotice(els.findFeedback, err.message, "error");
  }
}

function getAllergenListText(item) {
  if (item.allergens_unknown) return "Allergens: unknown";
  if (item.allergens && item.allergens.length > 0) {
    return `Allergens: ${item.allergens.join(", ")}`;
  }
  return "Allergens: none";
}

function syncFoodDetailOverlay(item, options = {}) {
  const { preserveQty = false, resetClaimBanner = false } = options;
  if (!item || !els.foodDetailOverlay) return;
  state.detailListingData = item;

  if (item.photo_path) {
    els.detailPhoto.src = item.photo_path;
    els.detailPhoto.alt = `${item.food} posted by ${item.donor_name || "donor"}`;
    if (els.detailIllustrativeNote) els.detailIllustrativeNote.classList.add("hidden");
  } else {
    const photo = matchFoodPhoto(item.food, item.diet);
    els.detailPhoto.src = photo.src;
    els.detailPhoto.alt = photo.alt;
    if (els.detailIllustrativeNote) els.detailIllustrativeNote.classList.remove("hidden");
  }

  els.detailDietBadge.textContent = item.diet;
  els.detailFoodTitle.textContent = item.food;
  els.detailDonorBtn.textContent = item.donor_name || "Donor";
  els.detailDonorBtn.dataset.donorId = String(item.donor_id || "");

  if (item.donor_rating_count > 0 && item.donor_average_rating != null) {
    els.detailDonorRating.textContent = `${Number(item.donor_average_rating).toFixed(1)} / 5 (${item.donor_rating_count})`;
  } else {
    els.detailDonorRating.textContent = "No ratings yet";
  }

  const cd = formatCountdown(item.expires_at);
  els.detailExpiryBadge.setAttribute("data-expires-at", item.expires_at);
  els.detailExpiryBadge.textContent = cd.text;
  els.detailExpiryBadge.className = `expiry-badge${cd.urgent ? " badge-urgent" : ""}${cd.pulse ? " urgent-pulse" : ""}`;

  els.detailLocation.textContent = item.location;
  els.detailUntil.textContent = `Good until ${formatIstShort(item.expires_at)}`;
  els.detailCountdown.setAttribute("data-expires-at", item.expires_at);
  els.detailCountdown.textContent = cd.text;
  els.detailCountdown.className = cd.urgent ? "urgent-text" : "muted-note";

  els.detailDietText.textContent = item.diet;
  els.detailAllergens.textContent = item.allergens_unknown
    ? "Unknown"
    : item.allergens && item.allergens.length > 0
    ? item.allergens.join(", ")
    : "None";

  els.detailDirectionsLink.href = buildMapsDirectionsUrl(item.location);
  els.detailShareLink.href = buildWhatsAppShareUrl(item);

  els.detailPortionsLeft.textContent = `${item.remaining} left`;
  els.detailPortionsTotal.textContent = `of ${item.total} portions`;
  const pct = item.remaining > 0 ? Math.max(4, Math.min(100, Math.round((item.remaining / item.total) * 100))) : 0;
  els.detailPortionsFill.style.width = `${pct}%`;

  const items = Array.isArray(item.included_items) ? item.included_items : [];
  els.detailIncludedList.innerHTML = "";
  if (items.length === 0) {
    els.detailIncludedEmpty.classList.remove("hidden");
  } else {
    els.detailIncludedEmpty.classList.add("hidden");
    for (const entry of items) {
      const li = document.createElement("li");
      li.textContent = entry;
      els.detailIncludedList.appendChild(li);
    }
  }

  const hasNutrition = [item.calories, item.protein_g, item.carbs_g, item.fat_g].some((v) => v != null);
  if (els.detailNutritionGrid && els.detailNutritionEmpty && els.detailNutritionSource) {
    if (hasNutrition) {
      els.detailNutritionEmpty.classList.add("hidden");
      els.detailNutritionGrid.classList.remove("hidden");
      els.detailNutritionSource.classList.remove("hidden");
      els.detailNutritionSource.textContent =
        item.nutrition_source === "donor" ? "Entered by donor" : "Approximate, per portion. AI estimate.";
      els.detailCalories.textContent = item.calories != null ? `${item.calories} kcal` : "-";
      els.detailProtein.textContent = item.protein_g != null ? `${item.protein_g} g` : "-";
      els.detailCarbs.textContent = item.carbs_g != null ? `${item.carbs_g} g` : "-";
      els.detailFat.textContent = item.fat_g != null ? `${item.fat_g} g` : "-";
    } else {
      els.detailNutritionGrid.classList.add("hidden");
      els.detailNutritionSource.classList.add("hidden");
      els.detailNutritionEmpty.classList.remove("hidden");
    }
  }

  if (resetClaimBanner && els.detailClaimSuccess) {
    els.detailClaimSuccess.classList.add("hidden");
  }

  const isExpired = Boolean(item.is_expired) || new Date(item.expires_at).getTime() <= Date.now();
  const isSoldOut = Number(item.remaining) <= 0;

  if (isExpired) {
    showNotice(els.detailStatusNotice, "This food listing has expired and is no longer available to reserve.", "error");
    els.detailReserveBtn.disabled = true;
    els.detailQtyInput.disabled = true;
  } else if (isSoldOut) {
    showNotice(els.detailStatusNotice, "This food listing has sold out.", "error");
    els.detailReserveBtn.disabled = true;
    els.detailQtyInput.disabled = true;
  } else {
    clearNotice(els.detailStatusNotice);
    els.detailReserveBtn.disabled = false;
    els.detailQtyInput.disabled = false;
    els.detailQtyInput.max = String(item.remaining);
    if (!preserveQty) {
      els.detailQtyInput.value = "1";
    }
  }
}

async function refreshOpenDetailListing() {
  if (state.detailListingId === null) return;
  const inFeed = state.listings.find((item) => item.id === state.detailListingId);
  if (inFeed) {
    syncFoodDetailOverlay(inFeed, { preserveQty: true, resetClaimBanner: false });
    return;
  }
  try {
    const latest = await apiFetch(`/listings/${state.detailListingId}`);
    syncFoodDetailOverlay(latest, { preserveQty: true, resetClaimBanner: false });
  } catch (err) {
    if (els.detailStatusNotice && els.detailReserveBtn && els.detailQtyInput) {
      showNotice(els.detailStatusNotice, err.message || "This listing is no longer available.", "error");
      els.detailReserveBtn.disabled = true;
      els.detailQtyInput.disabled = true;
    }
  }
}

function openFoodDetail(listingId) {
  const item = state.listings.find((x) => x.id === listingId);
  if (!item || !els.foodDetailOverlay) return;

  if (state.detailListingId === null) {
    state.detailSavedScrollY = window.scrollY || window.pageYOffset || 0;
    if (window.history && typeof window.history.pushState === "function") {
      try {
        window.history.pushState({ secondserveDetail: listingId }, "");
        state.detailHistoryPushed = true;
      } catch (_) {
        state.detailHistoryPushed = false;
      }
    }
  }

  state.detailListingId = listingId;
  syncFoodDetailOverlay(item, { preserveQty: false, resetClaimBanner: true });
  els.foodDetailOverlay.classList.remove("hidden");
  document.body.classList.add("detail-open");
  const scrollBody = els.foodDetailOverlay.querySelector(".detail-scroll-body");
  if (scrollBody) scrollBody.scrollTop = 0;
  if (els.detailCloseBtn) els.detailCloseBtn.focus();
}

function _hideFoodDetailDom() {
  const restoreY = state.detailSavedScrollY || 0;
  state.detailListingId = null;
  state.detailListingData = null;
  if (els.foodDetailOverlay) els.foodDetailOverlay.classList.add("hidden");
  document.body.classList.remove("detail-open");
  if (typeof window.scrollTo === "function") {
    window.scrollTo(0, restoreY);
    requestAnimationFrame(() => window.scrollTo(0, restoreY));
  }
}

function closeFoodDetail() {
  if (state.detailListingId === null) return;
  _hideFoodDetailDom();
  if (state.detailHistoryPushed && window.history && typeof window.history.back === "function") {
    state.detailHistoryPushed = false;
    try {
      window.history.back();
    } catch (_) {}
  }
}

async function handleDetailReserve() {
  if (state.detailListingId === null) return;
  const user = currentUser();
  if (!user || user.role !== "claimer") {
    showNotice(els.detailStatusNotice, "Select a claimer user first.", "error");
    return;
  }
  const qty = Number(els.detailQtyInput.value);
  if (!Number.isInteger(qty) || qty < 1) {
    showNotice(els.detailStatusNotice, "Quantity must be at least 1.", "error");
    return;
  }

  els.detailReserveBtn.disabled = true;
  clearNotice(els.detailStatusNotice);
  try {
    const claim = await apiFetch("/claims", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ listing_id: state.detailListingId, claimer_id: user.id, qty }),
    });

    els.detailClaimTitle.textContent = `${claim.qty} portions of ${claim.food} reserved!`;
    els.detailClaimDesc.textContent = `Pick up at ${claim.location} before ${formatIstShort(claim.hold_until)}.`;
    const hc = formatHoldCountdown(claim.hold_until);
    els.detailClaimHold.setAttribute("data-hold-until", claim.hold_until);
    els.detailClaimHold.textContent = hc.text;
    els.detailPickupCode.textContent = claim.pickup_code;
    els.detailClaimSuccess.classList.remove("hidden");
    launchCelebrationConfetti();

    await refreshFeed();
  } catch (err) {
    showNotice(els.detailStatusNotice, err.message, "error");
    await refreshFeed();
  } finally {
    const latest = state.detailListingData;
    const expired = latest && (Boolean(latest.is_expired) || new Date(latest.expires_at).getTime() <= Date.now());
    const soldOut = latest && Number(latest.remaining) <= 0;
    if (!expired && !soldOut) {
      els.detailReserveBtn.disabled = false;
    }
  }
}

async function refreshReservations() {
  const user = currentUser();
  if (!user || user.role !== "claimer") return;
  try {
    const claims = await apiFetch(`/claims?claimer_id=${user.id}`);
    state.claims = claims;
    renderClaimerHoldsInPlace();
  } catch (err) {
    showNotice(els.reservationsFeedback, err.message, "error");
  }
}

function buildFoodCard(item, animateIndex, keyPrefix) {
  const card = document.createElement("article");
  card.className = "food-card food-card-clickable";
  card.dataset.listingKey = `${keyPrefix}-${item.id}`;
  card.dataset.listingId = String(item.id);
  card.tabIndex = 0;

  card.addEventListener("click", (e) => {
    if (e.target && e.target.closest && e.target.closest("button, a, input, label, select, textarea")) {
      return;
    }
    openFoodDetail(item.id);
  });
  card.addEventListener("keydown", (e) => {
    if (e.target === card && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      openFoodDetail(item.id);
    }
  });

  if (!state.initialFeedRendered && animateIndex >= 0) {
    card.classList.add("card-enter");
    card.style.animationDelay = `${Math.min(animateIndex * 50, 220)}ms`;
  }

  const photoWrap = document.createElement("div");
  photoWrap.className = "card-photo-wrap";

  const img = document.createElement("img");
  img.className = "card-photo";
  img.loading = "lazy";
  img.addEventListener("error", () => {
    const fallback = matchFoodPhoto(item.food, item.diet);
    if (img.dataset.currentSrc !== fallback.src) {
      img.dataset.currentSrc = fallback.src;
      img.src = fallback.src;
      img.alt = fallback.alt;
      illNote.classList.remove("hidden");
    }
  });

  const scrim = document.createElement("div");
  scrim.className = "card-photo-scrim";
  scrim.setAttribute("aria-hidden", "true");

  const dietBadge = document.createElement("span");
  dietBadge.className = "diet-badge";
  dietBadge.textContent = item.diet;

  const badge = document.createElement("span");
  badge.className = "expiry-badge";

  const illNote = document.createElement("span");
  illNote.className = "illustrative-note";
  illNote.textContent = "Illustrative image";

  photoWrap.append(img, scrim, dietBadge, badge, illNote);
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
  const allergenSpan = document.createElement("span");
  allergenSpan.className = "listing-allergen-text";
  const donorSep = document.createElement("span");
  donorSep.textContent = " | Donor: ";
  const donorBtn = document.createElement("button");
  donorBtn.type = "button";
  donorBtn.className = "donor-link-btn";
  donorBtn.addEventListener("click", () => {
    const did = Number(donorBtn.dataset.donorId);
    if (did) openDonorProfile(did);
  });
  submeta.append(allergenSpan, donorSep, donorBtn);

  const includedHint = document.createElement("div");
  includedHint.className = "listing-included-hint";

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

  const linksRow = document.createElement("div");
  linksRow.className = "card-links-row";

  const dirLink = document.createElement("a");
  dirLink.className = "card-action-link directions-link";
  dirLink.target = "_blank";
  dirLink.rel = "noopener noreferrer";
  dirLink.textContent = "Get directions";

  const shareLink = document.createElement("a");
  shareLink.className = "card-action-link share-link";
  shareLink.target = "_blank";
  shareLink.rel = "noopener noreferrer";
  shareLink.textContent = "Share";

  linksRow.append(dirLink, shareLink);

  const bar = document.createElement("div");
  bar.className = "reserve-bar";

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
  body.append(titleEl, meta, submeta, includedHint, meter, linksRow, bar);
  card.appendChild(body);

  updateFoodCard(card, item);
  return card;
}

function updateFoodCard(card, item) {
  const img = card.querySelector(".card-photo");
  const illNote = card.querySelector(".illustrative-note");
  const badge = card.querySelector(".expiry-badge");
  const dietBadge = card.querySelector(".diet-badge");
  const titleEl = card.querySelector(".listing-food");
  const locEl = card.querySelector(".listing-loc");
  const untilEl = card.querySelector(".listing-until");
  const leftText = card.querySelector(".portions-left-text");
  const totalText = card.querySelector(".portions-total-text");
  const fillEl = card.querySelector(".portions-fill");
  const qtyInput = card.querySelector(".qty-input");

  if (item.photo_path) {
    if (img && img.dataset.currentSrc !== item.photo_path) {
      img.dataset.currentSrc = item.photo_path;
      img.src = item.photo_path;
      img.alt = `${item.food} posted by ${item.donor_name || "donor"}`;
    }
    if (illNote) illNote.classList.add("hidden");
  } else {
    const photo = matchFoodPhoto(item.food, item.diet);
    if (img && img.dataset.currentSrc !== photo.src) {
      img.dataset.currentSrc = photo.src;
      img.src = photo.src;
      img.alt = photo.alt;
    }
    if (illNote) illNote.classList.remove("hidden");
  }

  if (titleEl.textContent !== item.food) titleEl.textContent = item.food;
  if (dietBadge.textContent !== item.diet) dietBadge.textContent = item.diet;

  const cd = formatCountdown(item.expires_at);
  badge.setAttribute("data-expires-at", item.expires_at);
  badge.textContent = cd.text;
  badge.className = `expiry-badge${cd.urgent ? " badge-urgent" : ""}${cd.pulse ? " urgent-pulse" : ""}`;

  const locText = `Pickup: ${item.location}`;
  if (locEl.textContent !== locText) locEl.textContent = locText;

  const untilText = `Good until ${formatIstShort(item.expires_at)}`;
  if (untilEl.textContent !== untilText) untilEl.textContent = untilText;

  const allergenText = getAllergenListText(item);
  const allergenSpan = card.querySelector(".listing-allergen-text");
  const donorBtn = card.querySelector(".donor-link-btn");
  const includedHint = card.querySelector(".listing-included-hint");
  if (allergenSpan && allergenSpan.textContent !== allergenText) {
    allergenSpan.textContent = allergenText;
  }
  if (donorBtn) {
    const dName = item.donor_name || "Donor";
    if (donorBtn.textContent !== dName) donorBtn.textContent = dName;
    donorBtn.dataset.donorId = String(item.donor_id || "");
  }
  if (includedHint) {
    const inc = Array.isArray(item.included_items) ? item.included_items : [];
    const hintText =
      inc.length === 0
        ? "Contents not listed by donor"
        : inc.length <= 3
        ? `Includes: ${inc.join(", ")}`
        : `Includes: ${inc.slice(0, 3).join(", ")} (+${inc.length - 3} more)`;
    if (includedHint.textContent !== hintText) includedHint.textContent = hintText;
  }

  const leftStr = `${item.remaining} left`;
  const totalStr = `of ${item.total} portions`;
  if (leftText.textContent !== leftStr) leftText.textContent = leftStr;
  if (totalText.textContent !== totalStr) totalText.textContent = totalStr;

  const pct = Math.max(4, Math.min(100, Math.round((item.remaining / item.total) * 100)));
  fillEl.style.width = `${pct}%`;

  const dirLink = card.querySelector(".directions-link");
  const shareLink = card.querySelector(".share-link");
  if (dirLink) dirLink.href = buildMapsDirectionsUrl(item.location);
  if (shareLink) shareLink.href = buildWhatsAppShareUrl(item);

  if (qtyInput) {
    qtyInput.max = String(item.remaining);
    if (Number(qtyInput.value) > item.remaining) {
      qtyInput.value = String(Math.max(1, item.remaining));
    }
  }
}

function syncCardGrid(container, items, keyPrefix) {
  const existingById = new Map();
  for (const child of Array.from(container.children)) {
    existingById.set(Number(child.dataset.listingId), child);
  }

  const activeIds = new Set(items.map((item) => item.id));
  for (const [id, node] of existingById.entries()) {
    if (!activeIds.has(id)) {
      node.remove();
      existingById.delete(id);
    }
  }

  items.forEach((item, idx) => {
    let card = existingById.get(item.id);
    if (card) {
      updateFoodCard(card, item);
    } else {
      card = buildFoodCard(item, idx, keyPrefix);
    }

    const currentAtIdx = container.children[idx];
    if (currentAtIdx !== card) {
      container.insertBefore(card, currentAtIdx || null);
    }
  });
}

function renderClaimerFeedSections() {
  if (state.listings.length === 0) {
    els.endingSoonList.innerHTML = "";
    els.feedList.innerHTML = "";
    els.endingSoonSection.classList.add("hidden");
    els.allFoodSection.classList.add("hidden");

    const filtered = hasActiveFilters();
    els.feedEmptyTitle.textContent = filtered
      ? "No meals match your filters"
      : "No surplus food listed right now";
    els.feedEmptyDesc.textContent = filtered
      ? "Try clearing your diet or allergen filters to see all available dishes."
      : "Local kitchens, bakeries, and caterers post extra meals right before closing. Check back soon or review your active coupons.";
    els.emptyResetBtn.classList.toggle("hidden", !filtered);
    els.feedEmpty.classList.remove("hidden");
    state.initialFeedRendered = true;
    return;
  }

  els.feedEmpty.classList.add("hidden");

  const twoHoursMs = 2 * 60 * 60 * 1000;
  let endingSoon = state.listings.filter(
    (item) => new Date(item.expires_at).getTime() - Date.now() <= twoHoursMs
  );
  if (endingSoon.length === 0) {
    endingSoon = state.listings.slice(0, Math.min(2, state.listings.length));
  } else {
    endingSoon = endingSoon.slice(0, 4);
  }

  els.endingSoonSection.classList.remove("hidden");
  els.allFoodSection.classList.remove("hidden");

  syncCardGrid(els.endingSoonList, endingSoon, "soon");
  syncCardGrid(els.feedList, state.listings, "all");
  state.initialFeedRendered = true;
}

function buildStarSvg(filled) {
  const fill = filled ? "#d97706" : "none";
  const stroke = filled ? "#d97706" : "#94a3b8";
  return `<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" focusable="false"><polygon points="10,1.8 12.6,7.1 18.4,7.9 14.2,12 15.2,17.8 10,15 4.8,17.8 5.8,12 1.6,7.9 7.4,7.1" fill="${fill}" stroke="${stroke}" stroke-width="1.5" stroke-linejoin="round" /></svg>`;
}

function buildStarsRow(rating) {
  const wrap = document.createElement("span");
  wrap.className = "star-display";
  wrap.setAttribute("aria-label", `${rating} out of 5 stars`);
  let html = "";
  for (let i = 1; i <= 5; i += 1) {
    html += buildStarSvg(i <= rating);
  }
  wrap.innerHTML = html;
  return wrap;
}

function populateProfileView(targets, profile) {
  if (!targets || !profile) return;
  if (targets.listingsEl) targets.listingsEl.textContent = String(profile.listings_posted ?? 0);
  if (targets.listedEl) targets.listedEl.textContent = String(profile.meals_listed ?? 0);
  if (targets.givenEl) targets.givenEl.textContent = String(profile.meals_given ?? 0);
  if (targets.ratingEl) {
    targets.ratingEl.textContent =
      profile.average_rating != null ? `${Number(profile.average_rating).toFixed(1)} / 5` : "No ratings";
  }
  if (targets.countEl) targets.countEl.textContent = String(profile.rating_count ?? 0);

  const comments = Array.isArray(profile.recent_comments) ? profile.recent_comments : [];
  if (targets.commentsList) targets.commentsList.innerHTML = "";
  if (targets.commentsEmpty) targets.commentsEmpty.classList.toggle("hidden", comments.length > 0);

  if (!targets.commentsList) return;
  for (const item of comments) {
    const li = document.createElement("li");
    li.className = "comment-item";

    const meta = document.createElement("div");
    meta.className = "comment-item-meta";

    const foodSpan = document.createElement("span");
    foodSpan.className = "comment-item-food";
    foodSpan.textContent = item.food || "Surplus meal";

    const rightSpan = document.createElement("span");
    rightSpan.className = "muted-note";
    rightSpan.appendChild(buildStarsRow(item.rating));
    const timeText = document.createElement("span");
    timeText.textContent = ` (${item.rating}/5) - ${formatIstShort(item.created_at)}`;
    rightSpan.appendChild(timeText);

    meta.append(foodSpan, rightSpan);

    const body = document.createElement("p");
    body.className = "feedback-comment-text";
    body.textContent = item.comment || "";

    li.append(meta, body);
    targets.commentsList.appendChild(li);
  }
}

async function openDonorProfile(donorId) {
  if (!donorId || !els.donorProfileModal) return;
  state.activeProfileDonorId = donorId;
  els.donorProfileModal.classList.remove("hidden");
  clearNotice(els.modalDonorFeedback);
  els.modalDonorLoading.classList.remove("hidden");
  els.modalDonorBody.classList.add("hidden");
  els.modalDonorName.textContent = "Loading...";
  if (els.donorProfileClose) els.donorProfileClose.focus();

  try {
    const profile = await apiFetch(`/donors/${donorId}/profile`);
    if (state.activeProfileDonorId !== donorId) return;
    els.modalDonorName.textContent = profile.donor_name;
    populateProfileView(
      {
        listingsEl: els.modalProfListings,
        listedEl: els.modalProfListed,
        givenEl: els.modalProfGiven,
        ratingEl: els.modalProfRating,
        countEl: els.modalProfCount,
        commentsEmpty: els.modalProfCommentsEmpty,
        commentsList: els.modalProfCommentsList,
      },
      profile
    );
    els.modalDonorLoading.classList.add("hidden");
    els.modalDonorBody.classList.remove("hidden");
  } catch (err) {
    els.modalDonorLoading.classList.add("hidden");
    showNotice(els.modalDonorFeedback, err.message, "error");
  }
}

function closeDonorProfile() {
  state.activeProfileDonorId = null;
  if (els.donorProfileModal) {
    els.donorProfileModal.classList.add("hidden");
  }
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

  const couponLinks = document.createElement("div");
  couponLinks.className = "coupon-links-row";

  const dirLink = document.createElement("a");
  dirLink.className = "card-action-link directions-link";
  dirLink.target = "_blank";
  dirLink.rel = "noopener noreferrer";
  dirLink.textContent = "Get directions";

  const donorBtn = document.createElement("button");
  donorBtn.type = "button";
  donorBtn.className = "donor-link-btn coupon-donor-btn";
  donorBtn.addEventListener("click", () => {
    const did = Number(donorBtn.dataset.donorId);
    if (did) openDonorProfile(did);
  });

  couponLinks.append(dirLink, donorBtn);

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
    await handleCancelClaim(claim.id, e.currentTarget);
  });

  confirmBox.querySelector(".confirm-cancel-no").addEventListener("click", () => {
    state.confirmingCancelIds.delete(claim.id);
    updateCouponCard(card, state.claims.find((c) => c.id === claim.id) || claim);
  });

  actions.append(cancelBtn, confirmBox);

  const feedbackBox = document.createElement("div");
  feedbackBox.className = "coupon-feedback-box hidden";

  main.append(title, meta, couponLinks, actions, feedbackBox);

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

function updateCouponFeedbackBox(feedbackBox, claim) {
  if (!feedbackBox) return;
  if (claim.status !== "collected") {
    feedbackBox.className = "coupon-feedback-box hidden";
    feedbackBox.dataset.mode = "hidden";
    return;
  }

  if (claim.feedback_rating != null) {
    const savedComment = claim.feedback_comment || "";
    if (
      feedbackBox.dataset.mode === "saved" &&
      Number(feedbackBox.dataset.rating) === claim.feedback_rating &&
      feedbackBox.dataset.comment === savedComment
    ) {
      return;
    }
    feedbackBox.dataset.mode = "saved";
    feedbackBox.dataset.rating = String(claim.feedback_rating);
    feedbackBox.dataset.comment = savedComment;
    feedbackBox.className = "coupon-feedback-box feedback-saved-box";
    feedbackBox.innerHTML = "";

    const header = document.createElement("div");
    header.className = "feedback-saved-header";
    const labelSpan = document.createElement("span");
    labelSpan.textContent = "Your feedback:";
    const scoreSpan = document.createElement("span");
    scoreSpan.textContent = `(${claim.feedback_rating}/5)`;
    header.append(labelSpan, buildStarsRow(claim.feedback_rating), scoreSpan);
    feedbackBox.appendChild(header);

    if (savedComment) {
      const commentP = document.createElement("p");
      commentP.className = "feedback-comment-text";
      commentP.textContent = savedComment;
      feedbackBox.appendChild(commentP);
    }
    return;
  }

  // Keep draft inputs untouched across 5-second refreshes
  if (feedbackBox.dataset.mode === "form") {
    return;
  }
  feedbackBox.dataset.mode = "form";
  feedbackBox.className = "coupon-feedback-box";
  feedbackBox.innerHTML = "";

  if (!state.feedbackDrafts.has(claim.id)) {
    state.feedbackDrafts.set(claim.id, { rating: 5, comment: "" });
  }
  const draft = state.feedbackDrafts.get(claim.id);

  const heading = document.createElement("div");
  heading.className = "feedback-heading";
  heading.textContent = "Rate this collected food (1-5 stars)";

  const starPicker = document.createElement("div");
  starPicker.className = "star-picker";
  starPicker.setAttribute("role", "group");
  starPicker.setAttribute("aria-label", "Star rating");

  const starButtons = [];
  const syncStars = () => {
    starButtons.forEach((btn, idx) => {
      const val = idx + 1;
      const selected = val <= draft.rating;
      btn.classList.toggle("is-selected", selected);
      btn.setAttribute("aria-pressed", val === draft.rating ? "true" : "false");
      btn.innerHTML = buildStarSvg(selected);
    });
  };

  for (let i = 1; i <= 5; i += 1) {
    const sBtn = document.createElement("button");
    sBtn.type = "button";
    sBtn.className = "star-btn";
    sBtn.setAttribute("aria-label", `${i} star${i > 1 ? "s" : ""}`);
    sBtn.addEventListener("click", () => {
      draft.rating = i;
      syncStars();
    });
    starButtons.push(sBtn);
    starPicker.appendChild(sBtn);
  }
  syncStars();

  const textarea = document.createElement("textarea");
  textarea.className = "feedback-textarea";
  textarea.maxLength = 300;
  textarea.placeholder = "Optional short comment (e.g. fresh, well packed)...";
  textarea.value = draft.comment;
  textarea.addEventListener("input", () => {
    draft.comment = textarea.value;
  });

  const submitRow = document.createElement("div");
  submitRow.className = "feedback-submit-row";

  const submitBtn = document.createElement("button");
  submitBtn.type = "button";
  submitBtn.className = "btn btn-primary btn-small feedback-submit-btn";
  submitBtn.textContent = "Submit feedback";

  const errNote = document.createElement("span");
  errNote.className = "muted-note feedback-inline-error";

  submitBtn.addEventListener("click", async () => {
    await handleSubmitFeedback(claim.id, submitBtn, errNote);
  });

  submitRow.append(submitBtn, errNote);
  feedbackBox.append(heading, starPicker, textarea, submitRow);
}

function updateCouponCard(card, claim) {
  const title = card.querySelector(".listing-food");
  const metaSpans = card.querySelectorAll(".listing-meta > span");
  const [locEl, statusEl, holdEl] = metaSpans;
  const actions = card.querySelector(".coupon-actions");
  const dirLink = card.querySelector(".directions-link");
  const donorBtn = card.querySelector(".coupon-donor-btn");
  const feedbackBox = card.querySelector(".coupon-feedback-box");
  const cancelBtn = card.querySelector(".cancel-init-btn");
  const confirmBox = card.querySelector(".cancel-confirm-box");
  const stubNote = card.querySelector(".coupon-stub-note");

  card.classList.toggle("coupon-inactive", claim.status !== "reserved");

  title.textContent = `${claim.food} (${claim.qty} portions)`;
  locEl.textContent = `Pickup: ${claim.location}`;
  statusEl.textContent = `Status: ${claim.status}`;
  if (dirLink) dirLink.href = buildMapsDirectionsUrl(claim.location);
  if (donorBtn) {
    if (claim.donor_id && claim.donor_name) {
      donorBtn.textContent = `Donor: ${claim.donor_name}`;
      donorBtn.dataset.donorId = String(claim.donor_id);
      donorBtn.classList.remove("hidden");
    } else {
      donorBtn.classList.add("hidden");
    }
  }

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

  updateCouponFeedbackBox(feedbackBox, claim);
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

    els.celebrationTitle.textContent = `${claim.qty} portions of ${claim.food} reserved!`;
    els.celebrationDesc.textContent = `Pick up at ${claim.location} before ${formatIstShort(claim.hold_until)}.`;
    els.celebrationCode.textContent = claim.pickup_code;
    els.reserveCelebration.classList.remove("hidden");
    launchCelebrationConfetti();

    await refreshFeed();
  } catch (err) {
    showNotice(els.findFeedback, err.message, "error");
    await refreshFeed();
  } finally {
    btn.disabled = false;
  }
}

async function handleCancelClaim(claimId, confirmBtn) {
  const user = currentUser();
  if (!user || user.role !== "claimer") return;

  confirmBtn.disabled = true;
  clearNotice(els.reservationsFeedback);
  try {
    const cancelled = await apiFetch(`/claims/${claimId}/cancel`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claimer_id: user.id }),
    });
    state.confirmingCancelIds.delete(claimId);
    showNotice(
      els.reservationsFeedback,
      `Cancelled reservation for ${cancelled.qty} portions of ${cancelled.food}. Portions returned to the feed.`,
      "info"
    );
    await refreshReservations();
  } catch (err) {
    state.confirmingCancelIds.delete(claimId);
    showNotice(els.reservationsFeedback, err.message, "error");
    await refreshReservations();
  } finally {
    confirmBtn.disabled = false;
  }
}

async function handleSubmitFeedback(claimId, submitBtn, errNote) {
  const user = currentUser();
  if (!user || user.role !== "claimer") return;
  const draft = state.feedbackDrafts.get(claimId) || { rating: 5, comment: "" };

  submitBtn.disabled = true;
  if (errNote) errNote.textContent = "";
  clearNotice(els.reservationsFeedback);
  try {
    await apiFetch(`/claims/${claimId}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        claimer_id: user.id,
        rating: Number(draft.rating),
        comment: draft.comment ? draft.comment.trim() : null,
      }),
    });
    state.feedbackDrafts.delete(claimId);
    showNotice(els.reservationsFeedback, "Thank you! Your feedback has been saved.", "success");
    await refreshReservations();
  } catch (err) {
    if (errNote) errNote.textContent = err.message;
    showNotice(els.reservationsFeedback, err.message, "error");
    submitBtn.disabled = false;
  }
}

async function refreshDonorDashboard() {
  const user = currentUser();
  if (!user || user.role !== "donor") return;

  try {
    const dash = await apiFetch(`/donors/${user.id}/dashboard`);
    clearNotice(els.donorDashFeedback);
    els.donorDashboardTitle.textContent = `${dash.donor_name} dashboard`;
    animateNumber(els.donorStatOpen, dash.open_listings);
    animateNumber(els.donorStatReserved, dash.portions_reserved);
    animateNumber(els.donorStatCollected, dash.meals_collected);
    animateNumber(els.donorStatReturned, dash.portions_returned);

    populateProfileView(
      {
        listingsEl: els.donorProfListings,
        listedEl: els.donorProfListed,
        givenEl: els.donorProfGiven,
        ratingEl: els.donorProfRating,
        countEl: els.donorProfCount,
        commentsEmpty: els.donorProfCommentsEmpty,
        commentsList: els.donorProfCommentsList,
      },
      dash.profile
    );

    els.donorListingsTbody.innerHTML = "";
    if (!dash.listings || dash.listings.length === 0) {
      els.donorListingsEmpty.classList.remove("hidden");
      els.donorListingsTableWrap.classList.add("hidden");
      return;
    }

    els.donorListingsEmpty.classList.add("hidden");
    els.donorListingsTableWrap.classList.remove("hidden");

    for (const item of dash.listings) {
      const tr = document.createElement("tr");
      const allergenText = item.allergens_unknown
        ? "Unknown"
        : item.allergens && item.allergens.length > 0
        ? item.allergens.join(", ")
        : "None";
      const statusLabel =
        item.status === "open" ? "Open" : item.status === "sold_out" ? "Sold out" : "Expired";

      const cd = formatCountdown(item.expires_at);
      const timeHtml =
        item.status === "expired"
          ? `Expired (${escapeHtml(formatIstShort(item.expires_at))})`
          : `<span class="${cd.urgent ? "urgent-text" : ""}${cd.pulse ? " urgent-pulse" : ""}" data-expires-at="${escapeHtml(item.expires_at)}">${cd.text}</span> (${escapeHtml(formatIstShort(item.expires_at))})`;

      tr.innerHTML = `
        <td><strong>${escapeHtml(item.food)}</strong></td>
        <td>${item.remaining} / ${item.total}</td>
        <td>${escapeHtml(item.diet)}</td>
        <td>${escapeHtml(item.location)}</td>
        <td>${escapeHtml(allergenText)}</td>
        <td><span class="status-tag status-${escapeHtml(item.status)}">${statusLabel}</span></td>
        <td>${timeHtml}</td>
      `;
      els.donorListingsTbody.appendChild(tr);
    }
  } catch (err) {
    showNotice(els.donorDashFeedback, err.message, "error");
  }
}

async function refreshDonorClaims() {
  const user = currentUser();
  if (!user || user.role !== "donor") return;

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
          Claimer: ${escapeHtml(c.claimer_name)}${holdHtml ? " | " + holdHtml : ""}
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
          <button type="button" class="donor-link-btn bar-name" data-donor-id="${d.donor_id}">${escapeHtml(d.name)}</button>
          <span class="bar-count">${d.meals_saved} meals saved</span>
        </div>
        <div class="bar-track" aria-hidden="true">
          <div class="bar-fill" style="width: ${pct}%"></div>
        </div>
      `;
      const btn = row.querySelector(".donor-link-btn");
      if (btn) {
        btn.addEventListener("click", () => openDonorProfile(d.donor_id));
      }
      els.topDonorsList.appendChild(row);
    }
  } catch (err) {
    els.statsLoading.classList.add("hidden");
    showNotice(els.statsFeedback, err.message, "error");
  }
}

function refreshActiveTab() {
  if (state.activeTab === "find") return refreshFeed();
  if (state.activeTab === "reservations") return refreshReservations();
  if (state.activeTab === "impact") return refreshStats();
  if (state.activeTab === "donor-dashboard") return refreshDonorDashboard();
  if (state.activeTab === "donor-verify") return refreshDonorClaims();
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
  triggerVisiblePanelReveals(els.tabPanels[tabName]);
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

els.bannerCtaBtn.addEventListener("click", () => {
  const user = currentUser();
  if (user && user.role === "donor") {
    switchTab("donor-post");
  } else {
    switchTab("find");
  }
  document.querySelector(".main-content").scrollIntoView({ behavior: REDUCED_MOTION.matches ? "auto" : "smooth" });
});

els.celebrationViewBtn.addEventListener("click", () => switchTab("reservations"));
els.emptyReservationsBtn.addEventListener("click", () => switchTab("reservations"));
els.emptyFindFoodBtn.addEventListener("click", () => switchTab("find"));
els.donorGotoPostBtn.addEventListener("click", () => switchTab("donor-post"));
els.donorEmptyPostBtn.addEventListener("click", () => switchTab("donor-post"));
els.resetFiltersBtn.addEventListener("click", clearFilters);
els.emptyResetBtn.addEventListener("click", clearFilters);

els.userSelect.addEventListener("change", () => {
  state.currentUserId = Number(els.userSelect.value);
  localStorage.setItem("secondserve_user_id", String(state.currentUserId));
  state.confirmingCancelIds.clear();
  state.feedbackDrafts.clear();
  state.initialFeedRendered = false;
  closeDonorProfile();
  closeFoodDetail();
  els.reserveCelebration.classList.add("hidden");
  clearNotice(els.findFeedback);
  clearNotice(els.reservationsFeedback);
  clearNotice(els.donorDashFeedback);
  clearNotice(els.postFeedback);
  clearNotice(els.verifyFeedback);
  syncRoleEnvironment(true);
});

if (els.switchVeg) {
  els.switchVeg.addEventListener("change", () => handleDietSwitchChange("veg", els.switchVeg.checked));
}
if (els.switchNonVeg) {
  els.switchNonVeg.addEventListener("change", () => handleDietSwitchChange("non-veg", els.switchNonVeg.checked));
}
els.allergenFilters.addEventListener("change", refreshFeed);

if (els.donorProfileClose) {
  els.donorProfileClose.addEventListener("click", closeDonorProfile);
}
if (els.donorProfileModal) {
  els.donorProfileModal.addEventListener("click", (e) => {
    if (e.target === els.donorProfileModal) closeDonorProfile();
  });
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (state.activeProfileDonorId !== null) {
      closeDonorProfile();
    } else if (state.detailListingId !== null) {
      closeFoodDetail();
    }
  }
});

if (els.detailCloseBtn) {
  els.detailCloseBtn.addEventListener("click", closeFoodDetail);
}
if (els.detailReserveBtn) {
  els.detailReserveBtn.addEventListener("click", handleDetailReserve);
}
if (els.detailDonorBtn) {
  els.detailDonorBtn.addEventListener("click", () => {
    const did = Number(els.detailDonorBtn.dataset.donorId);
    if (did) openDonorProfile(did);
  });
}
if (els.detailViewResBtn) {
  els.detailViewResBtn.addEventListener("click", () => {
    closeFoodDetail();
    switchTab("reservations");
  });
}
window.addEventListener("popstate", () => {
  if (state.detailListingId !== null) {
    state.detailHistoryPushed = false;
    _hideFoodDetailDom();
  }
});

function hasDairyTriggerInItems(items) {
  return (items || []).some((entry) => /\b(curd|paneer)\b/i.test(entry));
}

function hasDairyInAllergenInput() {
  if (els.postAllergensUnknown && els.postAllergensUnknown.checked) return false;
  const parts = (els.postAllergens ? els.postAllergens.value : "")
    .split(",")
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean);
  return parts.includes("dairy");
}

function syncDairyAllergenPrompt() {
  if (!els.dairyAllergenPrompt) return;
  const needsPrompt = hasDairyTriggerInItems(state.postIncludedItems) && !hasDairyInAllergenInput();
  els.dairyAllergenPrompt.classList.toggle("hidden", !needsPrompt);
}

function syncThaliSuggestionsVisibility() {
  if (!els.thaliSuggestionsWrap || !els.postFood) return;
  const isThali = els.postFood.value.toLowerCase().includes("thali");
  els.thaliSuggestionsWrap.classList.toggle("hidden", !isThali);

  const selectedSet = new Set(state.postIncludedItems.map((x) => x.toLowerCase()));
  if (els.thaliSuggestionsChips) {
    els.thaliSuggestionsChips.querySelectorAll(".suggest-chip").forEach((chip) => {
      const val = (chip.dataset.item || "").toLowerCase();
      const active = selectedSet.has(val);
      chip.classList.toggle("is-selected", active);
      chip.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }
}

function renderPostIncludedItems() {
  if (!els.postItemsList) return;
  els.postItemsList.innerHTML = "";
  state.postIncludedItems.forEach((item, idx) => {
    const tag = document.createElement("span");
    tag.className = "included-tag";
    const text = document.createElement("span");
    text.textContent = item;
    const rem = document.createElement("button");
    rem.type = "button";
    rem.className = "included-tag-remove";
    rem.setAttribute("aria-label", `Remove ${item}`);
    rem.textContent = "\u00d7";
    rem.addEventListener("click", () => {
      state.postIncludedItems.splice(idx, 1);
      renderPostIncludedItems();
    });
    tag.append(text, rem);
    els.postItemsList.appendChild(tag);
  });
  syncThaliSuggestionsVisibility();
  syncDairyAllergenPrompt();
}

function addPostIncludedItemsFromInput(raw) {
  const pieces = String(raw || "")
    .split(",")
    .map((s) => s.trim().replace(/\s+/g, " "))
    .filter(Boolean);
  if (pieces.length === 0) return;

  const existing = new Set(state.postIncludedItems.map((x) => x.toLowerCase()));
  for (const piece of pieces) {
    const low = piece.toLowerCase();
    if (!existing.has(low)) {
      existing.add(low);
      state.postIncludedItems.push(piece);
    }
  }
  renderPostIncludedItems();
}

function toggleThaliSuggestion(itemName) {
  const low = String(itemName || "").trim().toLowerCase();
  if (!low) return;
  const idx = state.postIncludedItems.findIndex((x) => x.toLowerCase() === low);
  if (idx >= 0) {
    state.postIncludedItems.splice(idx, 1);
  } else {
    state.postIncludedItems.push(itemName);
  }
  renderPostIncludedItems();
}

if (els.postFood) {
  els.postFood.addEventListener("input", syncThaliSuggestionsVisibility);
}
if (els.postAllergens) {
  els.postAllergens.addEventListener("input", syncDairyAllergenPrompt);
}
if (els.postItemAddBtn) {
  els.postItemAddBtn.addEventListener("click", () => {
    addPostIncludedItemsFromInput(els.postItemInput.value);
    els.postItemInput.value = "";
    els.postItemInput.focus();
  });
}
if (els.postItemInput) {
  els.postItemInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addPostIncludedItemsFromInput(els.postItemInput.value);
      els.postItemInput.value = "";
    }
  });
}
if (els.thaliSuggestionsChips) {
  els.thaliSuggestionsChips.querySelectorAll(".suggest-chip").forEach((chip) => {
    chip.addEventListener("click", () => toggleThaliSuggestion(chip.dataset.item));
  });
}
if (els.dairyAllergenAddBtn) {
  els.dairyAllergenAddBtn.addEventListener("click", () => {
    if (els.postAllergensUnknown) {
      els.postAllergensUnknown.checked = false;
    }
    if (els.postAllergens) {
      els.postAllergens.disabled = false;
      const parts = els.postAllergens.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      if (!parts.some((p) => p.toLowerCase() === "dairy")) {
        parts.push("dairy");
      }
      els.postAllergens.value = parts.join(", ");
    }
    syncDairyAllergenPrompt();
  });
}

els.postAllergensUnknown.addEventListener("change", () => {
  const unknown = els.postAllergensUnknown.checked;
  els.postAllergens.disabled = unknown;
  if (unknown) els.postAllergens.value = "";
  syncDairyAllergenPrompt();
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

    state.postIncludedItems = Array.isArray(parsed.included_items) ? [...parsed.included_items] : [];
    renderPostIncludedItems();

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

function clearSelectedPhoto() {
  if (state.previewObjectUrl) {
    URL.revokeObjectURL(state.previewObjectUrl);
    state.previewObjectUrl = null;
  }
  if (els.postPhoto) els.postPhoto.value = "";
  if (els.postPhotoPreview) els.postPhotoPreview.src = "";
  if (els.postPhotoPreviewWrap) els.postPhotoPreviewWrap.classList.add("hidden");
}

els.postPhoto.addEventListener("change", () => {
  if (state.previewObjectUrl) {
    URL.revokeObjectURL(state.previewObjectUrl);
    state.previewObjectUrl = null;
  }
  const file = els.postPhoto.files && els.postPhoto.files[0];
  if (!file) {
    clearSelectedPhoto();
    return;
  }
  state.previewObjectUrl = URL.createObjectURL(file);
  els.postPhotoPreview.src = state.previewObjectUrl;
  els.postPhotoPreviewWrap.classList.remove("hidden");
});

els.postPhotoRemove.addEventListener("click", clearSelectedPhoto);

function getNutritionInputs() {
  return [els.postCalories, els.postProtein, els.postCarbs, els.postFat].filter(Boolean);
}

function hasAnyNutritionInput() {
  return getNutritionInputs().some((el) => el.value.trim() !== "");
}

function syncClearNutritionButton() {
  if (els.clearNutritionBtn) {
    els.clearNutritionBtn.classList.toggle("hidden", !hasAnyNutritionInput());
  }
}

function clearNutritionInputs() {
  for (const el of getNutritionInputs()) {
    el.value = "";
  }
  state.nutritionSource = null;
  syncClearNutritionButton();
  if (els.nutritionFeedback) clearNotice(els.nutritionFeedback);
}

for (const nInput of getNutritionInputs()) {
  nInput.addEventListener("input", () => {
    state.nutritionSource = hasAnyNutritionInput() ? "donor" : null;
    syncClearNutritionButton();
  });
}

if (els.clearNutritionBtn) {
  els.clearNutritionBtn.addEventListener("click", clearNutritionInputs);
}

if (els.estimateNutritionBtn) {
  els.estimateNutritionBtn.addEventListener("click", async () => {
    const food = els.postFood ? els.postFood.value.trim() : "";
    if (!food) {
      showNotice(els.nutritionFeedback, "Enter a food item name first to estimate nutrition.", "error");
      return;
    }

    els.estimateNutritionBtn.disabled = true;
    if (els.estimateNutritionStatus) els.estimateNutritionStatus.textContent = "Estimating...";
    clearNotice(els.nutritionFeedback);

    try {
      const res = await apiFetch("/listings/estimate-nutrition", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          food,
          diet: els.postDiet ? els.postDiet.value : null,
          included_items: [...state.postIncludedItems],
        }),
      });

      if (!res.available) {
        clearNutritionInputs();
        showNotice(
          els.nutritionFeedback,
          res.warning || "Nutrition not available. You can enter values manually or leave them blank.",
          "info"
        );
        return;
      }

      if (els.postCalories) els.postCalories.value = res.calories != null ? String(res.calories) : "";
      if (els.postProtein) els.postProtein.value = res.protein_g != null ? String(res.protein_g) : "";
      if (els.postCarbs) els.postCarbs.value = res.carbs_g != null ? String(res.carbs_g) : "";
      if (els.postFat) els.postFat.value = res.fat_g != null ? String(res.fat_g) : "";
      state.nutritionSource = "ai";
      syncClearNutritionButton();
      showNotice(
        els.nutritionFeedback,
        "Approximate per-portion nutrition filled. Edit or clear before posting if needed.",
        "success"
      );
    } catch (err) {
      clearNutritionInputs();
      showNotice(
        els.nutritionFeedback,
        "Nutrition not available right now. You can enter values manually or leave them blank.",
        "info"
      );
    } finally {
      els.estimateNutritionBtn.disabled = false;
      if (els.estimateNutritionStatus) els.estimateNutritionStatus.textContent = "";
    }
  });
}

els.listingForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const user = currentUser();
  if (!user || user.role !== "donor") return;

  const expiresVal = els.postExpires.value;
  if (!expiresVal) {
    showNotice(els.postFeedback, "Select an expiry date and time.", "error");
    return;
  }

  const readOptNum = (el, maxVal, isInt = false) => {
    if (!el || el.value.trim() === "") return { value: null };
    const n = Number(el.value);
    if (!Number.isFinite(n) || n < 0 || n > maxVal) {
      return { error: true };
    }
    return { value: isInt ? Math.round(n) : Math.round(n * 10) / 10 };
  };

  const cal = readOptNum(els.postCalories, 3000, true);
  const pro = readOptNum(els.postProtein, 250);
  const carb = readOptNum(els.postCarbs, 400);
  const fat = readOptNum(els.postFat, 200);
  if (cal.error || pro.error || carb.error || fat.error) {
    showNotice(
      els.postFeedback,
      "Nutrition values must be non-negative and realistic (calories <= 3000, protein <= 250g, carbs <= 400g, fat <= 200g).",
      "error"
    );
    return;
  }

  const hasNut = [cal.value, pro.value, carb.value, fat.value].some((v) => v !== null);
  const nutSource = hasNut ? state.nutritionSource || "donor" : null;

  const unknownAllergens = els.postAllergensUnknown.checked;
  const allergensList = unknownAllergens
    ? null
    : els.postAllergens.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

  els.postListingBtn.disabled = true;
  clearNotice(els.postFeedback);

  let photoPath = null;
  let uploadNotice = "";
  const selectedFile = els.postPhoto.files && els.postPhoto.files[0];
  if (selectedFile) {
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      const uploaded = await apiFetch("/uploads/photo", { method: "POST", body: fd });
      photoPath = uploaded.photo_path;
    } catch (uploadErr) {
      uploadNotice = ` Photo skipped (${uploadErr.message}); using default dish image.`;
    }
  }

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
        photo_path: photoPath,
        included_items: [...state.postIncludedItems],
        calories: cal.value,
        protein_g: pro.value,
        carbs_g: carb.value,
        fat_g: fat.value,
        nutrition_source: nutSource,
      }),
    });

    showNotice(
      els.postFeedback,
      `Posted "${created.food}" (${created.total} portions) at ${created.location}.${uploadNotice}`,
      uploadNotice ? "info" : "success"
    );
    els.listingForm.reset();
    els.donorMessage.value = "";
    els.postAllergens.disabled = false;
    state.postIncludedItems = [];
    renderPostIncludedItems();
    clearNutritionInputs();
    clearSelectedPhoto();
    setDefaultExpiryInput();
    clearNotice(els.parseFeedback);
  } catch (err) {
    showNotice(els.postFeedback, err.message, "error");
  } finally {
    els.postListingBtn.disabled = false;
  }
});

els.verifyForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const user = currentUser();
  if (!user || user.role !== "donor") return;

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
    els.verifyBtn.disabled = false;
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

function syncHeaderSpacer() {
  if (els.siteHeader && els.headerSpacer) {
    els.headerSpacer.style.height = `${els.siteHeader.offsetHeight}px`;
  }
}

function setupBannerScroll() {
  let ticking = false;
  let lastY = window.scrollY || 0;
  document.body.classList.add("nav-visible");
  syncHeaderSpacer();

  if ("ResizeObserver" in window && els.siteHeader) {
    new ResizeObserver(syncHeaderSpacer).observe(els.siteHeader);
  }
  window.addEventListener("resize", syncHeaderSpacer, { passive: true });

  function setHeaderVisible(visible) {
    els.siteHeader.classList.toggle("is-hidden", !visible);
    document.body.classList.toggle("nav-visible", visible);
  }

  function applyScrollState() {
    ticking = false;
    const y = Math.max(0, window.scrollY || 0);
    const delta = y - lastY;
    const headerH = els.siteHeader ? els.siteHeader.offsetHeight || 112 : 112;

    if (y <= 50) {
      setHeaderVisible(true);
      lastY = y;
    } else if (delta > 6 && y > headerH + 16) {
      setHeaderVisible(false);
      lastY = y;
    } else if (delta < -4) {
      setHeaderVisible(true);
      lastY = y;
    }

    if (REDUCED_MOTION.matches) {
      els.headBanner.style.opacity = "";
      els.bannerContent.style.opacity = "";
      els.bannerContent.style.transform = "";
      els.bannerPhoto.style.transform = "";
      return;
    }

    const shellHeight = els.bannerShell ? els.bannerShell.offsetHeight || 410 : 410;
    const progress = Math.min(1, Math.max(0, y / (shellHeight * 0.9)));

    els.headBanner.style.opacity = String(Math.max(0.08, 1 - progress * 0.92));
    els.bannerContent.style.opacity = String(Math.max(0, 1 - progress * 1.4));
    els.bannerContent.style.transform = `translateY(${-progress * 18}px)`;
    els.bannerPhoto.style.transform = `translateY(${progress * 28}px) scale(${1.02 + progress * 0.04})`;
  }

  window.addEventListener(
    "scroll",
    () => {
      if (!ticking) {
        ticking = true;
        requestAnimationFrame(applyScrollState);
      }
    },
    { passive: true }
  );

  applyScrollState();
}

async function init() {
  setDefaultExpiryInput();
  setupScrollReveals();
  setupBannerScroll();
  apiFetch("/config")
    .then((cfg) => {
      const demoNote = document.getElementById("demo-mode-note");
      if (demoNote && cfg && cfg.demo_mode) {
        demoNote.classList.remove("hidden");
      }
    })
    .catch(() => {});
  try {
    await loadUsers();
  } catch (err) {
    els.feedLoading.classList.add("hidden");
    showNotice(els.findFeedback, `Failed to load initial data: ${err.message}`, "error");
  }

  state.pollTimer = setInterval(refreshActiveTab, 5000);
  state.countdownTimer = setInterval(tickCountdowns, 1000);
}

init();
