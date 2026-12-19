// Shared helpers for index.html, vendor.html, and board.html. Vanilla JS, no build step.
(function () {
  const API = window.MP_CONFIG.API.replace(/\/$/, "");

  // JSON call to the MandiPulse API. Throws an Error with the server's message on non-2xx.
  async function api(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["content-type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(API + path, opts);
    const text = await res.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch (e) { data = { error: text }; }
    if (!res.ok) {
      const err = new Error((data && data.error) || ("HTTP " + res.status));
      err.status = res.status;   // callers can react to e.g. 409 (photo mismatch) or 429 (daily limit)
      err.data = data;
      throw err;
    }
    return data;
  }

  function param(name) {
    return new URLSearchParams(location.search).get(name);
  }

  function marketId() {
    return param("market") || window.MP_CONFIG.DEFAULT_MARKET;
  }

  // Local names for common items (English key = what the API stores).
  const ITEM_NAMES = {
    tomato: { ta: "தக்காளி", hi: "टमाटर", te: "టమాటా" },
    onion: { ta: "வெங்காயம்", hi: "प्याज़", te: "ఉల్లిపాయ" },
    potato: { ta: "உருளைக்கிழங்கு", hi: "आलू", te: "బంగాళాదుంప" },
    spinach: { ta: "கீரை", hi: "पालक", te: "పాలకూర" },
    coriander: { ta: "கொத்தமல்லி", hi: "धनिया", te: "కొత్తిమీర" },
    brinjal: { ta: "கத்தரிக்காய்", hi: "बैंगन", te: "వంకాయ" },
    carrot: { ta: "கேரட்", hi: "गाजर", te: "క్యారెట్" },
    banana: { ta: "வாழைப்பழம்", hi: "केला", te: "అరటి" },
  };
  const POPULAR_ITEMS = ["tomato", "onion", "potato", "spinach", "coriander"];

  function localName(item, lang) {
    const n = ITEM_NAMES[item];
    return (n && n[lang]) || "";
  }

  // Words vendors may type in English letters (romanized Tamil / Hindi / Telugu) -> English key.
  const ROMAN = {
    tomato: ["thakkali", "takkali", "tamatar", "tamata", "tomatoes"],
    onion: ["vengayam", "venkayam", "pyaz", "pyaaz", "kanda", "ullipaya", "onions"],
    potato: ["urulaikizhangu", "urulai", "aloo", "alu", "bangaladumpa", "potatoes"],
    spinach: ["keerai", "palak", "palakura"],
    coriander: ["kothamalli", "kothamali", "dhaniya", "dhania", "kottimeera", "cilantro"],
    brinjal: ["kathirikai", "kathrikai", "baingan", "vankaya", "eggplant", "brinjals"],
    carrot: ["gajar", "carrots"],
    banana: ["vazhaipazham", "valaipalam", "kela", "arati", "bananas"],
  };
  const ITEM_LOOKUP = {};
  for (const [en, names] of Object.entries(ITEM_NAMES)) {
    ITEM_LOOKUP[en] = en;
    for (const local of Object.values(names)) ITEM_LOOKUP[local.normalize("NFC")] = en;
  }
  for (const [en, words] of Object.entries(ROMAN)) for (const w of words) ITEM_LOOKUP[w] = en;
  ITEM_LOOKUP["प्याज".normalize("NFC")] = "onion"; // without the nukta

  // "தக்காளி" / "Tamatar " / "tomato" -> "tomato". Unknown words come back lowercased as typed.
  function normalizeItem(text) {
    // NFC: phones can type letters like "ज़" as one or two code points.
    const s = String(text || "").normalize("NFC").trim().toLowerCase().replace(/\s+/g, " ");
    return ITEM_LOOKUP[s] || s;
  }

  // True if a search query matches an item's English name, local names, or romanized synonyms.
  function matchesItemQuery(item, query) {
    const q = String(query || "").normalize("NFC").trim().toLowerCase();
    if (!q) return true;
    const key = String(item || "").toLowerCase();
    if (key.includes(q)) return true;
    if (ITEM_LOOKUP[q] === key) return true;
    const names = ITEM_NAMES[key];
    if (names) {
      for (const local of Object.values(names)) {
        if (local.normalize("NFC").toLowerCase().includes(q)) return true;
      }
    }
    const romans = ROMAN[key];
    if (romans && romans.some((w) => w.includes(q))) return true;
    return false;
  }

  // Fill a <datalist> with English values labelled in the vendor's language ("tomato" · தக்காளி).
  function fillItemList(datalist, lang) {
    const short = String(lang || "").slice(0, 2);
    datalist.replaceChildren();
    for (const en of Object.keys(ITEM_NAMES)) {
      const o = document.createElement("option");
      o.value = en;
      const local = ITEM_NAMES[en][short];
      if (local) o.label = local + " · " + en;
      datalist.append(o);
    }
  }

  function titleCase(s) {
    return String(s || "").replace(/\b\w/g, (c) => c.toUpperCase());
  }

  // Small DOM helper: el("div", {class: "x"}, "text", childNode). Text is always set as text (no HTML injection).
  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") node.className = v;
      else node.setAttribute(k, v);
    }
    for (const c of children) {
      if (c === null || c === undefined || c === false) continue;
      node.append(c instanceof Node ? c : String(c));
    }
    return node;
  }

  function agoText(date) {
    const s = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
    if (s < 60) return s + " s ago";
    const m = Math.round(s / 60);
    return m < 60 ? m + " min ago" : Math.round(m / 60) + " h ago";
  }

  function formatClockTime(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }

  function rupees(n) {
    return n === null || n === undefined ? "–" : "₹" + Math.round(Number(n));
  }

  function formatVisibility(m) {
    if (m === null || m === undefined) return "–";
    const num = Number(m);
    if (!isFinite(num)) return "–";
    return num >= 1000 ? (num / 1000).toFixed(1) + " km" : Math.round(num) + " m";
  }

  // Remove decorative leading weather emojis from server alert messages so we pair them with single-color Lucide icons.
  function stripLeadingEmoji(text) {
    return String(text || "").replace(/^[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\uFE0F\s]+/u, "").trim();
  }

  // Small crisp SVG pulse mark used in the header logo (no innerHTML).
  function brandMark() {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "20");
    svg.setAttribute("height", "20");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2.4");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M3 13h3.8l2.4-6 3.5 11 2.7-7.5 1.8 2.5H21");
    svg.appendChild(path);
    return svg;
  }

  window.MP = {
    api,
    param,
    marketId,
    ITEM_NAMES,
    POPULAR_ITEMS,
    localName,
    normalizeItem,
    matchesItemQuery,
    fillItemList,
    titleCase,
    el,
    agoText,
    formatClockTime,
    rupees,
    formatVisibility,
    stripLeadingEmoji,
    brandMark,
  };
})();
