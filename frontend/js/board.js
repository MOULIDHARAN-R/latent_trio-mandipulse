// Public price board: GET /board/{marketId} every 20 s (CONTEXT.md section 7).
(function () {
  const { api, marketId, localName, titleCase, el, agoText, param } = window.MP;
  const REFRESH_MS = 20000;
  const market = marketId();
  const lang = param("lang") || "ta"; // second-language item names (Tamil by default for the Madurai demo)
  let lastOk = null;

  const $ = (id) => document.getElementById(id);

  function rupees(n) {
    return n === null || n === undefined ? "–" : "₹" + Math.round(Number(n));
  }

  function badgeChip(b) {
    if (b.mode === "packaged") {
      if (b.expired) return el("span", { class: "badge bad" }, "⛔ Expired: do not sell");
      if (b.nearExpiry) return el("span", { class: "badge warn" }, "⏳ Near expiry" + (b.expDate ? " (" + b.expDate + ")" : ""));
      return el("span", { class: "badge" }, "📦 Exp " + (b.expDate || "checked"));
    }
    const grade = b.grade ? "Grade " + b.grade : "";
    const text = b.label || grade || "Checked";
    const cls = b.grade === "C" ? "badge warn" : "badge";
    return el("span", { class: cls }, "🥬 " + text);
  }

  function renderBanners(data) {
    const box = $("banners");
    box.replaceChildren();
    const fog = data.fog;
    if (fog && fog.active && fog.message) {
      box.append(el("div", { class: "banner fog" }, fog.message));
    }
    if (fog && fog.coldMessage) {
      box.append(el("div", { class: "banner cold" }, fog.coldMessage));
    }
    if (data.mode === "CLEARANCE") {
      box.append(el("div", { class: "banner clear" }, "⚡ Evening clearance is on: fresh stock at a discount. See below."));
    }
  }

  function renderItems(data) {
    const list = $("items");
    list.replaceChildren();
    const badgesByItem = {};
    for (const b of data.badges || []) {
      (badgesByItem[b.item] = badgesByItem[b.item] || []).push(b);
    }

    for (const it of data.items || []) {
      const local = localName(it.item, lang);
      const badges = badgesByItem[it.item] || [];
      list.append(el("li", { class: "item" },
        el("div", { class: "name" }, titleCase(it.item), local ? el("span", { class: "local" }, local) : null),
        el("div", { class: "range" }, rupees(it.low) + "–" + rupees(it.high),
          el("span", { class: "unit" }, " /" + (it.unit || "kg"))),
        el("div", { class: "meta" },
          "n = " + it.n + (it.n === 1 ? " stall" : " stalls") + " · typical " + rupees(it.median),
          it.fogApplied ? el("span", { class: "fogtag" }, " · 🌫️ fog-adjusted") : null),
        badges.length ? el("div", { class: "badges" }, ...badges.map(badgeChip)) : null,
      ));
    }
    $("empty").classList.toggle("hidden", (data.items || []).length > 0);
  }

  function renderClearance(data) {
    const on = data.mode === "CLEARANCE" && (data.clearance || []).length > 0;
    $("clearance").classList.toggle("hidden", !on);
    const list = $("clearList");
    list.replaceChildren();
    if (!on) return;
    for (const c of data.clearance) {
      list.append(el("li", { class: "item" },
        el("div", { class: "name" }, titleCase(c.item)),
        el("div", { class: "range" }, rupees(c.price), el("span", { class: "unit" }, " /" + (c.unit || "kg"))),
        el("div", { class: "meta" },
          (c.discountPct ? c.discountPct + "% off" : "Discount") + (c.qty ? " · " + c.qty + " " + (c.unit || "kg") + " left" : "")),
      ));
    }
  }

  async function load() {
    try {
      const data = await api("GET", "/board/" + encodeURIComponent(market));
      const name = (data.market && data.market.name) || market;
      $("market").textContent = name;
      document.title = "MandiPulse · " + name;
      renderBanners(data);
      renderClearance(data);
      renderItems(data);
      $("error").classList.add("hidden");
      lastOk = new Date();
      tick();
    } catch (e) {
      $("error").textContent = "Couldn't refresh (" + e.message + "). Showing the last prices; retrying in 20 s.";
      $("error").classList.remove("hidden");
    }
  }

  function tick() {
    if (lastOk) $("updated").textContent = "updated " + agoText(lastOk);
  }

  load();
  setInterval(load, REFRESH_MS);
  setInterval(tick, 1000);
  // Refresh straight away when the shopper comes back to the tab.
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
})();
