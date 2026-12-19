// Shared helpers for vendor.html and board.html. Vanilla JS, no build step.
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
    if (!res.ok) throw new Error((data && data.error) || ("HTTP " + res.status));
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

  function localName(item, lang) {
    const n = ITEM_NAMES[item];
    return (n && n[lang]) || "";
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

  window.MP = { api, param, marketId, localName, titleCase, el, agoText };
})();
