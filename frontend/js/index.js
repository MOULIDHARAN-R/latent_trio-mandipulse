// Market gate landing page: live snapshot of GET /board/{marketId} + copyable board link.
(function () {
  const {
    api, marketId, localName, titleCase, el, rupees, formatVisibility,
    formatClockTime, stripLeadingEmoji, brandMark,
  } = window.MP;
  const icon = window.MP_ICON;
  const market = marketId();
  const mq = encodeURIComponent(market);
  const $ = (id) => document.getElementById(id);

  $("brandMark").replaceChildren(brandMark());
  $("homeLink").href = "index.html?market=" + mq;
  $("navBoard").href = "board.html?market=" + mq;
  $("navVendor").href = "vendor.html?market=" + mq;
  $("ctaBoard").href = "board.html?market=" + mq;
  $("ctaVendor").href = "vendor.html?market=" + mq;
  $("snapLink").href = "board.html?market=" + mq;
  // The printed QR opens the demo market only, so hide it for other markets.
  $("gateQr").classList.toggle("hidden", market !== "demo");

  const boardUrl = new URL("board.html?market=" + mq, location.href).href;
  $("copyBtn").onclick = async () => {
    try {
      await navigator.clipboard.writeText(boardUrl);
      $("copyLabel").textContent = "Board link copied";
      $("copyIcon").replaceChildren(icon("check", { size: 15 }));
    } catch (_) {
      $("copyLabel").textContent = boardUrl;
    }
    setTimeout(() => {
      $("copyLabel").textContent = "Copy board link";
      $("copyIcon").replaceChildren(icon("copy", { size: 15 }));
    }, 2600);
  };

  async function loadSnapshot() {
    try {
      const data = await api("GET", "/board/" + mq);
      const name = (data.market && data.market.name) || market;
      $("snapMarket").textContent = name;
      $("marketCaption").textContent = "Active market: " + name;
      $("snapStatus").textContent = formatClockTime(data.updatedAt) || "Live";

      const fog = data.fog;
      const weatherBox = $("snapWeather");
      if (fog && fog.active) {
        weatherBox.className = "snapshot-weather fog";
        const msg = stripLeadingEmoji(stripLeadingEmoji(fog.message).replace(/^Simulated fog for demo:\s*/i, ""));
        weatherBox.replaceChildren(
          icon("cloud-fog", { size: 15 }),
          el("span", {}, msg + (fog.simulated ? " (simulated)" : "")),
        );
      } else if (fog) {
        weatherBox.className = "snapshot-weather";
        weatherBox.replaceChildren(
          icon("sun", { size: 15 }),
          el("span", { class: "tnum" },
            `Routes clear · ${formatVisibility(fog.minVisibilityM)}`
            + (fog.minTempC != null ? ` · ${Number(fog.minTempC).toFixed(1)} °C` : ""),
          ),
        );
      } else {
        weatherBox.className = "snapshot-weather";
        weatherBox.replaceChildren(icon("cloud-fog", { size: 15 }), el("span", {}, "Weather check pending"));
      }

      const items = data.items || [];
      const list = $("snapList");
      list.replaceChildren();
      if (!items.length) {
        list.append(el("li", { class: "snapshot-row" }, el("span", { class: "muted small" }, "No prices reported yet today.")));
      } else {
        for (const it of items.slice(0, 5)) {
          const local = localName(it.item, "ta");
          list.append(el("li", { class: "snapshot-row" },
            el("div", { style: "min-width:0" },
              el("span", { class: "snapshot-name" }, titleCase(it.item)),
              local ? el("span", { class: "snapshot-local" }, local) : null,
            ),
            el("div", { class: "snapshot-price" },
              `${rupees(it.low)}–${rupees(it.high)}`,
              el("span", { class: "snapshot-unit" }, " /" + (it.unit || "kg")),
            ),
          ));
        }
      }
      const totalReports = items.reduce((sum, it) => sum + (Number(it.n) || 0), 0);
      $("snapCount").textContent = `${items.length} items · ${totalReports} stall reports`;
    } catch (e) {
      $("snapDot").classList.add("stale");
      $("snapStatus").textContent = "Offline";
      $("snapMarket").textContent = market;
      $("snapList").replaceChildren(
        el("li", { class: "snapshot-row" }, el("span", { class: "muted small" }, "Couldn't load live preview. Open the board to retry.")),
      );
    }
  }

  loadSnapshot();
})();
