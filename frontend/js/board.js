// Public price board: GET /board/{marketId} every 20 s (CONTEXT.md section 7).
(function () {
  const {
    api, marketId, localName, titleCase, el, agoText, param,
    matchesItemQuery, formatClockTime, rupees, formatVisibility, stripLeadingEmoji, brandMark,
  } = window.MP;
  const icon = window.MP_ICON;

  const REFRESH_MS = 20000;
  const market = marketId();
  let lang = normalizeLang(param("lang") || "ta");
  let filterQuery = "";
  let lastData = null;
  let lastOk = null;
  let loading = false;
  const openBadges = new Set(); // preserves expanded badge drawers across 20 s auto-refresh

  const $ = (id) => document.getElementById(id);

  function normalizeLang(v) {
    const s = String(v || "").toLowerCase().slice(0, 2);
    return ["ta", "hi", "te", "en"].includes(s) ? s : "ta";
  }

  function syncNavLinks() {
    const m = encodeURIComponent(market);
    $("homeLink").href = "index.html?market=" + m;
    $("boardNavLink").href = "board.html?market=" + m + (lang !== "ta" ? "&lang=" + lang : "");
    $("vendorLink").href = "vendor.html?market=" + m;
    $("emptyVendorLink").href = "vendor.html?market=" + m;
    $("railVendorLink").href = "vendor.html?market=" + m;
  }

  function updateLangButtons() {
    for (const btn of $("langSeg").querySelectorAll("button[data-lang]")) {
      btn.setAttribute("aria-pressed", btn.dataset.lang === lang ? "true" : "false");
    }
  }

  function badgeKey(b, idx) {
    return [b.stallId || "", b.item || "", b.mode || "", b.checkedAt || idx].join("#");
  }

  function badgeTone(b) {
    if (b.mode === "packaged") {
      if (b.expired) return "bad";
      if (b.nearExpiry) return "warn";
      if (!b.expDate) return "neutral";
      return "ok";
    }
    return b.grade === "C" ? "warn" : "ok";
  }

  function badgeIconName(b) {
    if (b.mode === "packaged") {
      if (b.expired) return "circle-x";
      if (b.nearExpiry) return "triangle-alert";
      if (!b.expDate) return "package";
      return "shield-check";
    }
    return b.grade === "C" ? "triangle-alert" : "shield-check";
  }

  function badgeLabel(b) {
    if (b.mode === "packaged") {
      if (b.expired) return "Expired: do not sell";
      if (b.nearExpiry) return (b.label || "Near expiry") + (b.expDate ? " · " + b.expDate : "");
      if (b.unsureExpDate) return "Expiry unclear: check label";
      return b.expDate ? "Exp " + b.expDate : "Expiry date not readable";
    }
    const grade = b.grade ? "Grade " + b.grade : "";
    const short = b.label || grade || "Checked";
    return (grade && b.label && !short.toLowerCase().includes("grade"))
      ? short + " · " + grade
      : short;
  }

  function renderBadgeDetail(b, detailId) {
    const kvs = [];
    if (b.mode === "produce") {
      if (b.grade) kvs.push(["Grade", "Grade " + b.grade]);
      if (b.bestWithinHrs != null) kvs.push(["Best within", b.bestWithinHrs + " h"]);
    } else {
      if (b.mfgDate) kvs.push(["MFG date", b.mfgDate]);
      if (b.expDate) kvs.push(["EXP date", b.expDate]);
      else if (b.unsureExpDate) kvs.push(["EXP reading", "Unclear (low confidence)"]);
      if (b.bestBeforeMonths != null) kvs.push(["Best before", b.bestBeforeMonths + " months"]);
    }
    if (b.confidence != null) kvs.push(["Confidence", Math.round(Number(b.confidence) * 100) + "%"]);
    if (b.stallId) kvs.push(["Stall", b.stallId]);
    if (b.checkedAt) kvs.push(["Checked", formatClockTime(b.checkedAt)]);

    const grid = kvs.length
      ? el("dl", { class: "badge-detail-grid" },
          ...kvs.map(([k, v]) => el("div", { class: "badge-kv" }, el("dt", {}, k), el("dd", {}, v))))
      : null;

    const reasons = Array.isArray(b.reasons) && b.reasons.length
      ? el("ul", { class: "badge-reasons" }, ...b.reasons.map((r) => el("li", {}, r)))
      : null;

    const rawText = b.rawText
      ? el("p", { class: "xs ink-2", style: "margin:4px 0" }, el("strong", {}, "Label text: "), b.rawText)
      : null;

    return el("div", { class: "badge-detail", id: detailId },
      grid,
      reasons,
      rawText,
      el("p", { class: "badge-disclaimer" }, "AI-assisted visual check, not a lab test."),
    );
  }

  function renderBadges(badges) {
    if (!badges.length) return null;
    const row = el("div", { class: "badges-row" });
    const drawers = [];

    badges.forEach((b, idx) => {
      const key = badgeKey(b, idx);
      const isOpen = openBadges.has(key);
      const detailId = "bd-" + key.replace(/[^a-zA-Z0-9_-]/g, "-");
      const tone = badgeTone(b);
      const btn = el("button", {
        type: "button",
        class: "badge-btn" + (tone === "ok" ? "" : " " + tone),
        "aria-expanded": isOpen ? "true" : "false",
        "aria-controls": detailId,
      },
        icon(badgeIconName(b), { size: 15 }),
        el("span", {}, badgeLabel(b) + (b.stallId ? " · " + b.stallId : "")),
        icon("chevron-down", { size: 14, class: "chev" }),
      );
      const detail = isOpen ? renderBadgeDetail(b, detailId) : null;
      btn.onclick = () => {
        if (openBadges.has(key)) openBadges.delete(key);
        else openBadges.add(key);
        if (lastData) renderItems(lastData);
      };
      row.append(btn);
      if (detail) drawers.push(detail);
    });

    return el("div", {}, row, ...drawers);
  }

  function renderBandMeter(it) {
    const low = Number(it.low);
    const high = Number(it.high);
    const med = Number(it.median);
    if (!isFinite(low) || !isFinite(high)) return null;

    // Frame the track symmetrically around the item's own band so narrow & wide spreads both read clearly.
    const pad = Math.max((high - low) * 0.65, med * 0.08, 3);
    const min = Math.max(0, low - pad);
    const max = high + pad;
    const span = Math.max(max - min, 1);
    const pct = (v) => Math.max(2, Math.min(98, ((v - min) / span) * 100));

    const leftPct = pct(low);
    const rightPct = pct(high);
    const medPct = isFinite(med) ? pct(med) : (leftPct + rightPct) / 2;

    return el("div", {
      class: "item-spread-col",
      "aria-label": `Range ${rupees(low)} to ${rupees(high)}, typical ${rupees(med)}`,
    },
      el("div", { class: "band-meter" },
        el("div", {
          class: "band-fill" + (it.fogApplied ? " fogged" : ""),
          style: `left:${leftPct.toFixed(1)}%;width:${Math.max(4, rightPct - leftPct).toFixed(1)}%`,
        }),
        el("div", {
          class: "band-median",
          style: `left:${medPct.toFixed(1)}%`,
          title: `Typical ${rupees(med)}`,
        }),
      ),
      el("div", { class: "band-labels" },
        el("span", {}, rupees(low)),
        el("span", {}, "typical ", el("strong", {}, rupees(med))),
        el("span", {}, rupees(high)),
      ),
    );
  }

  function renderBanners(data) {
    const box = $("banners");
    box.replaceChildren();
    const strip = $("weatherStrip");
    strip.replaceChildren();
    const fog = data.fog;

    if (fog && fog.active && fog.message) {
      const msg = stripLeadingEmoji(stripLeadingEmoji(fog.message).replace(/^Simulated fog for demo:\s*/i, ""));
      const metaParts = [];
      if (fog.minVisibilityM != null) metaParts.push("Visibility " + formatVisibility(fog.minVisibilityM));
      if (fog.multiplier && Number(fog.multiplier) > 1) metaParts.push("Upper bound ×" + Number(fog.multiplier).toFixed(2) + " heuristic");
      if (fog.checkedAt) metaParts.push("Checked " + formatClockTime(fog.checkedAt));
      box.append(el("div", { class: "banner fog", role: "status" },
        icon("cloud-fog", { size: 20 }),
        el("div", { class: "banner-main" },
          el("p", { class: "banner-title" },
            msg,
            fog.simulated ? el("span", { class: "sim-tag" }, "Simulated for demo") : null,
          ),
          metaParts.length ? el("p", { class: "banner-meta tnum" }, metaParts.join(" · ")) : null,
        ),
      ));
    }

    if (fog && fog.coldMessage) {
      const msg = stripLeadingEmoji(stripLeadingEmoji(fog.coldMessage).replace(/^Simulated for demo:\s*/i, ""));
      box.append(el("div", { class: "banner cold", role: "status" },
        icon("thermometer-snowflake", { size: 20 }),
        el("div", { class: "banner-main" },
          el("p", { class: "banner-title" },
            msg,
            fog.simulated ? el("span", { class: "sim-tag" }, "Simulated for demo") : null,
          ),
          fog.minTempC != null ? el("p", { class: "banner-meta tnum" }, "Min highway temperature " + Number(fog.minTempC).toFixed(1) + " °C") : null,
        ),
      ));
    }

    if (data.mode === "CLEARANCE") {
      box.append(el("div", { class: "banner clear", role: "status" },
        icon("zap", { size: 20 }),
        el("div", { class: "banner-main" },
          el("p", { class: "banner-title" }, "Evening clearance is active"),
          el("p", { class: "banner-meta" }, "Fresh stock listed at a discount below."),
        ),
      ));
    }

    // When fog is NOT active, show the live highway telemetry calmly so shoppers & judges see the monitor is running.
    if (fog && !fog.active) {
      strip.classList.remove("hidden");
      strip.append(
        el("span", { class: "weather-strip-lead" },
          icon("sun", { size: 16 }),
          el("span", {},
            el("strong", {}, "Feeder routes clear"),
            fog.worstPoint ? el("span", { class: "muted" }, " · " + fog.worstPoint) : null,
          ),
        ),
        fog.minVisibilityM != null
          ? el("span", { class: "weather-strip-item tnum" }, icon("eye", { size: 15 }), "Visibility ", el("strong", {}, formatVisibility(fog.minVisibilityM)))
          : null,
        fog.minTempC != null
          ? el("span", { class: "weather-strip-item tnum" }, icon("thermometer", { size: 15 }), el("strong", {}, Number(fog.minTempC).toFixed(1) + " °C"))
          : null,
        fog.checkedAt
          ? el("span", { class: "weather-strip-item tnum muted" }, icon("clock", { size: 14 }), "Checked " + formatClockTime(fog.checkedAt))
          : null,
      );
    } else {
      strip.classList.add("hidden");
    }
  }

  function visibilityMarkerPct(visM) {
    // Piecewise linear so 200 m sits at 22%, 1000 m at 50%, 10 km+ near 92%.
    const v = Math.max(0, Number(visM));
    if (v <= 200) return (v / 200) * 22;
    if (v <= 1000) return 22 + ((v - 200) / 800) * 28;
    return Math.min(96, 50 + (Math.min(v - 1000, 19000) / 19000) * 46);
  }

  function renderWeatherPanel(data) {
    const body = $("weatherBody");
    const fog = data.fog;
    if (!fog) {
      body.replaceChildren(
        el("p", { class: "small muted", style: "margin:0" }, "No highway reading yet for today. EventBridge checks Open-Meteo every 15 minutes."),
      );
      return;
    }

    const vis = fog.minVisibilityM;
    const statusText = fog.multiplier >= 1.15
      ? "Dense fog alert"
      : fog.multiplier > 1
        ? "Moderate fog alert"
        : "Routes clear";

    const gauge = vis != null
      ? el("div", { class: "vis-gauge", "aria-label": `Minimum highway visibility ${formatVisibility(vis)}` },
          el("div", { class: "vis-track" },
            el("div", { class: "vis-seg-dense" }),
            el("div", { class: "vis-seg-mod" }),
            el("div", { class: "vis-seg-clear" }),
            el("div", { class: "vis-marker", style: `left:${visibilityMarkerPct(vis).toFixed(1)}%` }),
          ),
          el("div", { class: "vis-scale tnum" },
            el("span", {}, "< 200 m"),
            el("span", {}, "1 km"),
            el("span", {}, "Clear"),
          ),
        )
      : null;

    body.replaceChildren(
      el("div", { class: "small", style: "margin-bottom:4px;font-weight:600;color:var(--ink)" },
        statusText,
        fog.simulated ? el("span", { class: "sim-tag" }, "Demo") : null,
      ),
      gauge,
      el("dl", { class: "rail-kv" },
        el("div", { class: "rail-kv-row" },
          el("dt", {}, "Lowest visibility"),
          el("dd", {}, formatVisibility(vis)),
        ),
        el("div", { class: "rail-kv-row" },
          el("dt", {}, "Route"),
          el("dd", {}, fog.worstPoint || "–"),
        ),
        el("div", { class: "rail-kv-row" },
          el("dt", {}, "Min temperature"),
          el("dd", {}, fog.minTempC != null ? Number(fog.minTempC).toFixed(1) + " °C" : "–"),
        ),
        el("div", { class: "rail-kv-row" },
          el("dt", {}, "Upper-bound factor"),
          el("dd", {}, "×" + Number(fog.multiplier || 1).toFixed(2)),
        ),
        el("div", { class: "rail-kv-row" },
          el("dt", {}, "Last checked"),
          el("dd", {}, formatClockTime(fog.checkedAt) || "–"),
        ),
      ),
    );
  }

  function renderSummary(allItems, shownItems, allBadges) {
    const reports = shownItems.reduce((acc, it) => acc + (Number(it.n) || 0), 0);
    const totalReports = allItems.reduce((acc, it) => acc + (Number(it.n) || 0), 0);
    const stats = $("summaryStats");

    if (filterQuery.trim() && shownItems.length !== allItems.length) {
      stats.replaceChildren(
        el("span", {}, el("strong", {}, shownItems.length), " of ", el("strong", {}, allItems.length), " items"),
        el("span", {}, el("strong", {}, reports), reports === 1 ? " stall report" : " stall reports"),
        allBadges.length ? el("span", {}, el("strong", {}, allBadges.length), allBadges.length === 1 ? " checked badge" : " checked badges") : null,
      );
    } else {
      stats.replaceChildren(
        el("span", {}, el("strong", {}, allItems.length), allItems.length === 1 ? " item" : " items"),
        el("span", {}, el("strong", {}, totalReports), totalReports === 1 ? " stall report" : " stall reports"),
        allBadges.length ? el("span", {}, el("strong", {}, allBadges.length), allBadges.length === 1 ? " checked badge" : " checked badges") : null,
      );
    }
  }

  function renderItems(data) {
    const list = $("items");
    list.replaceChildren();
    const allItems = data.items || [];
    const allBadges = data.badges || [];

    // Only show filter input once there are enough items to scan.
    $("filterWrap").classList.toggle("hidden", allItems.length < 4);
    $("filterClear").classList.toggle("hidden", !filterQuery);

    const badgesByItem = {};
    for (const b of allBadges) {
      (badgesByItem[b.item] = badgesByItem[b.item] || []).push(b);
    }

    const shown = filterQuery.trim()
      ? allItems.filter((it) => matchesItemQuery(it.item, filterQuery))
      : allItems;

    renderSummary(allItems, shown, allBadges);

    for (const it of shown) {
      const local = lang === "en" ? "" : localName(it.item, lang);
      const badges = badgesByItem[it.item] || [];
      const n = Number(it.n) || 0;

      list.append(el("li", { class: "item-row" },
        el("div", { class: "item-main" },
          el("div", { class: "item-name-col" },
            el("div", { class: "item-en" }, titleCase(it.item)),
            local ? el("div", { class: "item-local" }, local) : null,
            el("div", { class: "item-meta tnum" },
              n + (n === 1 ? " stall" : " stalls"),
              it.fogApplied
                ? el("span", { class: "fog-inline" }, " · ", icon("cloud-fog", { size: 13 }), "Fog-adjusted")
                : null,
            ),
          ),
          renderBandMeter(it),
          el("div", { class: "item-price-col" },
            el("div", { class: "item-range" }, rupees(it.low) + "–" + rupees(it.high)),
            el("div", { class: "item-unit" }, "per " + (it.unit || "kg")),
          ),
        ),
        renderBadges(badges),
      ));
    }

    const isEmpty = shown.length === 0;
    $("empty").classList.toggle("hidden", !isEmpty);
    const filtering = allItems.length > 0 && filterQuery.trim().length > 0;
    $("emptyMsg").textContent = filtering
      ? `No items match “${filterQuery.trim()}”.`
      : "No prices reported yet today.";
    $("emptyVendorLink").classList.toggle("hidden", filtering);
    $("emptyClearBtn").classList.toggle("hidden", !filtering);

    renderUnpriced(data, badgesByItem);
  }

  // Badges for things with no price row today (usually packets like milk or bread).
  function renderUnpriced(data, badgesByItem) {
    const priced = new Set((data.items || []).map((it) => it.item));
    const list = $("packList");
    list.replaceChildren();
    const rest = Object.keys(badgesByItem).filter((item) => !priced.has(item)).sort();
    for (const item of rest) {
      const local = lang === "en" ? "" : localName(item, lang);
      list.append(el("li", { class: "item-row" },
        el("div", { class: "item-name-col" },
          el("div", { class: "item-en" }, titleCase(item)),
          local ? el("div", { class: "item-local" }, local) : null,
        ),
        renderBadges(badgesByItem[item]),
      ));
    }
    $("packaged").classList.toggle("hidden", rest.length === 0);
  }

  function renderClearance(data) {
    const on = data.mode === "CLEARANCE" && (data.clearance || []).length > 0;
    $("clearance").classList.toggle("hidden", !on);
    const list = $("clearList");
    list.replaceChildren();
    if (!on) return;
    for (const c of data.clearance) {
      const local = lang === "en" ? "" : localName(c.item, lang);
      list.append(el("li", { class: "item-row clearance-row" },
        el("div", { class: "item-main" },
          el("div", { class: "item-name-col" },
            el("div", { class: "item-en" },
              titleCase(c.item),
              c.discountPct ? el("span", { class: "discount-chip tnum" }, c.discountPct + "% off") : null,
            ),
            local ? el("div", { class: "item-local" }, local) : null,
            el("div", { class: "item-meta tnum" },
              (c.qty ? c.qty + " " + (c.unit || "kg") + " left" : "Limited stock")
              + (c.stallId ? " · " + c.stallId : ""),
            ),
          ),
          el("div", { class: "item-spread-col small muted" }, c.badge || "Evening clearance crate"),
          el("div", { class: "item-price-col" },
            el("div", { class: "item-range" }, rupees(c.price)),
            el("div", { class: "item-unit" }, "per " + (c.unit || "kg")),
          ),
        ),
      ));
    }
  }

  async function load() {
    if (loading) return;
    loading = true;
    $("refreshIcon").classList.add("spin");
    $("refreshBtn").disabled = true;
    try {
      const data = await api("GET", "/board/" + encodeURIComponent(market));
      lastData = data;
      const name = (data.market && data.market.name) || market;
      $("market").textContent = name;
      document.title = "MandiPulse · " + name;
      renderBanners(data);
      renderWeatherPanel(data);
      renderClearance(data);
      renderItems(data);
      $("error").classList.add("hidden");
      $("liveDot").classList.remove("stale");
      lastOk = new Date();
      tick();
    } catch (e) {
      $("errorText").textContent = "Couldn't refresh (" + e.message + "). Keeping the last prices; retrying in 20 s.";
      $("error").classList.remove("hidden");
      $("liveDot").classList.add("stale");
    } finally {
      loading = false;
      $("refreshIcon").classList.remove("spin");
      $("refreshBtn").disabled = false;
    }
  }

  function tick() {
    if (lastOk) $("updated").textContent = "Updated " + agoText(lastOk);
  }

  // Events
  $("brandMark").replaceChildren(brandMark());
  syncNavLinks();
  updateLangButtons();

  $("langSeg").addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-lang]");
    if (!btn) return;
    lang = btn.dataset.lang;
    updateLangButtons();
    syncNavLinks();
    const u = new URL(location.href);
    u.searchParams.set("lang", lang);
    try { history.replaceState(null, "", u.pathname + u.search); } catch (_) {}
    if (lastData) {
      renderClearance(lastData);
      renderItems(lastData);
    }
  });

  $("filterInput").addEventListener("input", (e) => {
    filterQuery = e.target.value;
    if (lastData) renderItems(lastData);
  });
  const clearFilter = () => {
    filterQuery = "";
    $("filterInput").value = "";
    if (lastData) renderItems(lastData);
    $("filterInput").focus();
  };
  $("filterClear").onclick = clearFilter;
  $("emptyClearBtn").onclick = clearFilter;
  $("refreshBtn").onclick = load;
  $("retryBtn").onclick = load;

  // Evening deals by email: POST /subscribe -> AWS sends a "Confirm subscription" email (SNS).
  function subMessage(tone, text) {
    $("subMsg").className = "note " + tone;
    $("subMsgText").textContent = text;
  }
  $("subForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = $("subEmail").value.trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      subMessage("err", "Enter a valid email address.");
      return;
    }
    $("subBtn").disabled = true;
    try {
      await api("POST", "/subscribe", { marketId: market, email });
      subMessage("ok", "Check your inbox and tap “Confirm subscription” in the email from AWS. Deals arrive only after you confirm.");
      $("subEmail").value = "";
    } catch (err) {
      subMessage("err", err.status === 429
        ? "Too many sign-ups today. Please try again tomorrow."
        : "Couldn't sign you up: " + err.message);
    } finally {
      $("subBtn").disabled = false;
    }
  });

  load();
  setInterval(load, REFRESH_MS);
  setInterval(tick, 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
})();
