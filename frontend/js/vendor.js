// Vendor page: pick language once -> tap mic -> speak -> Processing… -> confirm card -> save (CONTEXT.md section 7).
// Flow: POST /upload-url -> PUT audio to S3 -> POST /voice -> poll GET /voice/{jobId} -> confirm -> POST /prices.
(function () {
  const {
    api, marketId, titleCase, normalizeItem, fillItemList, localName,
    POPULAR_ITEMS, rupees, el, brandMark,
  } = window.MP;
  const icon = window.MP_ICON;
  const market = marketId();
  const $ = (id) => document.getElementById(id);

  const MAX_RECORD_MS = 15000;   // auto-stop so a forgotten recording doesn't run on (keeps clips under 300 KB)
  const MIN_RECORD_MS = 800;
  const POLL_MS = 2500;
  const POLL_TIMEOUT_MS = 120000;
  const SEED_STALLS = /^stall-0[1-6]$/; // used by scripts/seed.py (its --reset deletes them)

  // Key labels in English + the vendor's language.
  const LANGS = {
    "ta-IN": { native: "தமிழ்", sub: "Tamil", name: "தமிழ் Tamil", speak: "தட்டி விலையைச் சொல்லுங்கள்", stop: "நிறுத்த தட்டவும்", wait: "செயலாக்கம்…", save: "சேமி", next: "அடுத்த விலை", saved: "சேமிக்கப்பட்டது", fresh: "புத்துணர்வு சோதனை", expiry: "காலாவதி தேதி", flash: "மாலை தள்ளுபடி" },
    "hi-IN": { native: "हिन्दी", sub: "Hindi", name: "हिन्दी Hindi", speak: "टैप करें और दाम बोलें", stop: "रोकने के लिए टैप करें", wait: "प्रोसेस हो रहा है…", save: "सेव करें", next: "अगला दाम", saved: "सेव हो गया", fresh: "ताज़गी जाँचें", expiry: "एक्सपायरी देखें", flash: "शाम की छूट" },
    "te-IN": { native: "తెలుగు", sub: "Telugu", name: "తెలుగు Telugu", speak: "నొక్కి ధర చెప్పండి", stop: "ఆపడానికి నొక్కండి", wait: "ప్రాసెస్ అవుతోంది…", save: "సేవ్ చేయండి", next: "తదుపరి ధర", saved: "సేవ్ అయింది", fresh: "తాజాదనం చూడండి", expiry: "గడువు తేదీ చూడండి", flash: "సాయంత్రం తగ్గింపు" },
    "en-IN": { native: "English", sub: "India (en-IN)", name: "English", speak: "", stop: "", wait: "", save: "", next: "", saved: "", fresh: "", expiry: "", flash: "" },
  };
  const EXAMPLES = {
    "ta-IN": "“thakkali kilo muppadhu rooba”",
    "hi-IN": "“tamatar tees rupaye kilo”",
    "te-IN": "“tomato kilo muppai rupayalu”",
    "en-IN": "“tomato thirty rupees a kilo”",
  };

  function bi(en, key) {
    const local = LANGS[state.lang] && LANGS[state.lang][key];
    return local ? en + " · " + local : en;
  }

  const state = {
    lang: localStorage.getItem("mp.lang") || "",
    stall: localStorage.getItem("mp.stall") || "",
    recorder: null,
    chunks: [],
    startedAt: 0,
    stopTimer: null,
    recInterval: null,
    transcript: "",
    busy: false,
    boardItems: {}, // cached from GET /board/{marketId} for live reference preview in #confirm
    lastSavedItem: "",
    previewUrl: null,
    mode: "NORMAL",          // board mode; the Flash clear card shows only in CLEARANCE
    flashDiscount: 30,
    flashBusy: false,
  };

  const STEP_ORDER = ["setup", "speak", "confirm", "done"];

  function show(id) {
    for (const s of STEP_ORDER) $(s).classList.toggle("hidden", s !== id);
    const activeIdx = STEP_ORDER.indexOf(id);
    for (const node of $("stepsBar").querySelectorAll(".step-item")) {
      const idx = STEP_ORDER.indexOf(node.dataset.step);
      node.classList.toggle("active", idx === activeIdx);
      node.classList.toggle("done", idx < activeIdx);
    }
    window.scrollTo(0, 0);
  }

  function setError(boxId, textId, msg) {
    $(textId).textContent = msg || "";
    $(boxId).classList.toggle("hidden", !msg);
  }

  function setStatus(id, text, spinning) {
    const node = $(id);
    if (!text) {
      node.replaceChildren();
      return;
    }
    if (spinning) {
      node.replaceChildren(icon("loader-circle", { size: 16, class: "spin" }), el("span", {}, text));
    } else {
      node.replaceChildren(el("span", {}, text));
    }
  }

  // ---------- Quick item chips ----------
  function renderChips(containerId, inputId, onPick) {
    const box = $(containerId);
    const short = String(state.lang || "").slice(0, 2);
    const current = normalizeItem($(inputId).value);
    box.replaceChildren();
    for (const key of POPULAR_ITEMS) {
      const local = localName(key, short);
      const chip = el("button", {
        type: "button",
        class: "chip" + (current === key ? " on" : ""),
      }, titleCase(key) + (local ? " · " + local : ""));
      chip.onclick = () => {
        $(inputId).value = key;
        renderChips(containerId, inputId, onPick);
        if (onPick) onPick(key);
      };
      box.append(chip);
    }
  }

  // ---------- Setup ----------
  function renderLangs() {
    const box = $("langs");
    box.replaceChildren();
    for (const [code, l] of Object.entries(LANGS)) {
      const selected = code === state.lang;
      const b = el("button", {
        type: "button",
        class: "lang-tile",
        "aria-pressed": selected ? "true" : "false",
      },
        el("span", { class: "lang-check" }, icon("check", { size: 17 })),
        el("span", { class: "lang-native" }, l.native),
        el("span", { class: "lang-sub" }, l.sub),
      );
      b.onclick = () => { state.lang = code; renderLangs(); };
      box.append(b);
    }
  }

  function renderSetup() {
    renderLangs();
    $("stallInput").value = state.stall;
  }

  $("setupDone").onclick = () => {
    const stall = $("stallInput").value.trim().toLowerCase().replace(/\s+/g, "-");
    if (!state.lang) return setError("setupErr", "setupErrText", "Pick your language first.");
    if (!stall || stall.includes("#")) return setError("setupErr", "setupErrText", "Enter a stall name or number (no #).");
    if (SEED_STALLS.test(stall)) return setError("setupErr", "setupErrText", "That name is reserved for demo data. Pick another.");
    setError("setupErr", "setupErrText", "");
    state.stall = stall;
    localStorage.setItem("mp.lang", state.lang);
    localStorage.setItem("mp.stall", stall);
    enterSpeak();
  };

  $("changeSetup").onclick = () => { renderSetup(); show("setup"); };

  // ---------- Speak ----------
  function enterSpeak(prefillPhotoItem) {
    $("stallName").textContent = state.stall;
    $("langName").textContent = LANGS[state.lang].name;
    setMic("idle");
    setError("speakErr", "speakErrText", "");
    setStatus("status", "", false);
    $("micHint").textContent = "Say e.g. " + (EXAMPLES[state.lang] || "");
    fillItemList($("itemList"), state.lang);
    if (prefillPhotoItem) $("pItem").value = prefillPhotoItem;
    renderChips("pChips", "pItem");
    const setBiLabel = (id, en, key) => {
      const local = LANGS[state.lang] && LANGS[state.lang][key];
      $(id).replaceChildren(
        el("span", {}, en),
        local ? el("span", { class: "btn-bi-local" }, local) : null,
      );
    };
    setBiLabel("checkFreshLabel", "Check freshness", "fresh");
    setBiLabel("scanExpiryLabel", "Scan expiry", "expiry");
    $("flashTitle").textContent = bi("Flash clear", "flash");
    renderChips("cChips", "cItem", onFlashItem);
    renderDiscounts();
    updateFlashPrice();
    if (!window.MediaRecorder || !navigator.mediaDevices) {
      setError("speakErr", "speakErrText", "This browser can't record audio. Use “Type the price instead”.");
      $("mic").disabled = true;
    }
    show("speak");
  }

  function setMic(mode) {
    const mic = $("mic");
    const stage = $("micStage");
    mic.classList.toggle("recording", mode === "recording");
    mic.classList.toggle("busy", mode === "busy");
    stage.classList.toggle("is-recording", mode === "recording");
    mic.disabled = mode === "busy";
    mic.setAttribute("aria-label",
      mode === "recording" ? "Stop recording" :
      mode === "busy" ? "Processing audio" :
      "Tap to record price");

    const iconName = mode === "recording" ? "square" : mode === "busy" ? "loader-circle" : "mic";
    $("micIcon").replaceChildren(icon(iconName, {
      size: mode === "recording" ? 44 : 58,
      strokeWidth: mode === "recording" ? 2.2 : 1.75,
      class: mode === "busy" ? "spin" : "",
    }));

    const localKey = mode === "recording" ? "stop" : mode === "busy" ? "wait" : "speak";
    $("micLabelEn").textContent =
      mode === "recording" ? "Tap to stop" :
      mode === "busy" ? "Processing…" :
      "Tap and speak the price";
    const localText = LANGS[state.lang] && LANGS[state.lang][localKey];
    $("micLabelLocal").textContent = localText || "";
    $("micLabelLocal").classList.toggle("hidden", !localText);
    $("recMeter").classList.toggle("hidden", mode !== "recording");
  }

  function stopRecMeter() {
    clearInterval(state.recInterval);
    state.recInterval = null;
    $("recBarFill").style.width = "0%";
    $("recTime").textContent = "0:00";
  }

  function startRecMeter() {
    stopRecMeter();
    const tick = () => {
      const elapsed = Math.min(MAX_RECORD_MS, Date.now() - state.startedAt);
      const sec = Math.floor(elapsed / 1000);
      $("recTime").textContent = "0:" + String(sec).padStart(2, "0");
      $("recBarFill").style.width = ((elapsed / MAX_RECORD_MS) * 100).toFixed(1) + "%";
    };
    tick();
    state.recInterval = setInterval(tick, 120);
  }

  function pickMimeType() {
    // Chrome/Android: webm (opus). Safari/iPhone: mp4. Transcribe accepts both.
    const options = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus", "audio/ogg"];
    return options.find((t) => MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)) || "";
  }

  $("mic").onclick = () => {
    if (state.busy) return;
    if (state.recorder && state.recorder.state === "recording") stopRecording();
    else startRecording();
  };

  async function startRecording() {
    setError("speakErr", "speakErrText", "");
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      return setError("speakErr", "speakErrText", "Microphone blocked. Allow the mic for this site, or type the price instead.");
    }
    const mimeType = pickMimeType();
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    state.recorder = rec;
    state.chunks = [];
    rec.ondataavailable = (e) => { if (e.data && e.data.size) state.chunks.push(e.data); };
    rec.onstop = () => {
      stopRecMeter();
      stream.getTracks().forEach((t) => t.stop());
      const type = (rec.mimeType || mimeType || "audio/webm").split(";")[0];
      const blob = new Blob(state.chunks, { type });
      if (Date.now() - state.startedAt < MIN_RECORD_MS || blob.size < 1000) {
        setMic("idle");
        setStatus("status", "Too short. Hold on a moment longer and speak the price.", false);
        return;
      }
      processAudio(blob, type);
    };
    rec.start();
    state.startedAt = Date.now();
    state.stopTimer = setTimeout(stopRecording, MAX_RECORD_MS);
    setMic("recording");
    startRecMeter();
    setStatus("status", "Listening… speak clearly.", false);
  }

  function stopRecording() {
    clearTimeout(state.stopTimer);
    stopRecMeter();
    if (state.recorder && state.recorder.state === "recording") state.recorder.stop();
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function processAudio(blob, type) {
    state.busy = true;
    setMic("busy");
    try {
      setStatus("status", "Step 1 of 2 · Uploading audio…", true);
      const up = await api("POST", "/upload-url", { kind: "audio", contentType: type });
      // The PUT must send exactly the Content-Type that was signed (plain, without ;codecs=...).
      const put = await fetch(up.url, { method: "PUT", headers: { "Content-Type": up.contentType || type }, body: blob });
      if (!put.ok) throw new Error("upload failed (" + put.status + ")");

      setStatus("status", "Step 2 of 2 · Transcribing & reading price (~10–20 s)…", true);
      const { jobId } = await api("POST", "/voice", { marketId: market, stallId: state.stall, lang: state.lang, audioKey: up.key });

      const t0 = Date.now();
      let result;
      while (true) {
        await sleep(POLL_MS);
        result = await api("GET", "/voice/" + encodeURIComponent(jobId));
        if (result.status !== "IN_PROGRESS") break;
        const s = Math.round((Date.now() - t0) / 1000);
        setStatus("status", "Step 2 of 2 · Reading speech… " + s + " s", true);
        if (Date.now() - t0 > POLL_TIMEOUT_MS) throw new Error("took too long");
      }
      if (result.status === "FAILED") throw new Error("couldn't understand the audio" + (result.reason ? " (" + result.reason + ")" : ""));
      openConfirm(result.transcript || "", result.extracted || null);
    } catch (e) {
      setError("speakErr", "speakErrText", "Sorry: " + e.message + ". Try again, or type the price.");
      setStatus("status", "", false);
      setMic("idle");
    } finally {
      state.busy = false;
    }
  }

  $("typeInstead").onclick = () => openConfirm("", null, true);

  // ---------- Band reference helper ----------
  function renderBandBar(band, pinPrice, isWarn) {
    const low = Number(band.low);
    const high = Number(band.high);
    const med = Number(band.median);
    const vals = [low, high, med];
    if (isFinite(pinPrice) && pinPrice > 0) vals.push(pinPrice);
    const spread = Math.max(high - low, med * 0.15, 4);
    const min = Math.max(0, Math.min(...vals) - spread * 0.35);
    const max = Math.max(...vals) + spread * 0.35;
    const span = Math.max(max - min, 1);
    const pct = (v) => Math.max(2, Math.min(98, ((v - min) / span) * 100));

    return el("div", {},
      el("div", { class: "band-meter" },
        el("div", {
          class: "band-fill" + (band.fogApplied ? " fogged" : ""),
          style: `left:${pct(low).toFixed(1)}%;width:${Math.max(4, pct(high) - pct(low)).toFixed(1)}%`,
        }),
        isFinite(med) ? el("div", { class: "band-median", style: `left:${pct(med).toFixed(1)}%` }) : null,
        isFinite(pinPrice) && pinPrice > 0
          ? el("div", {
              class: "band-pin" + (isWarn ? " warn" : ""),
              style: `left:${pct(pinPrice).toFixed(1)}%`,
              title: "Your price " + rupees(pinPrice),
            })
          : null,
      ),
      el("div", { class: "band-labels" },
        el("span", {}, "Low ", el("strong", {}, rupees(low))),
        el("span", {}, "Typical ", el("strong", {}, rupees(med))),
        el("span", {}, "High ", el("strong", {}, rupees(high))),
      ),
    );
  }

  function updateRefPreview() {
    const item = normalizeItem($("fItem").value);
    const price = Number($("fPrice").value);
    const unit = $("fUnit").value;
    const band = state.boardItems[item];
    const box = $("refBand");
    const warn = $("preWarn");

    if (!band) {
      box.classList.add("hidden");
      warn.classList.add("hidden");
      return;
    }

    const n = Number(band.n) || 0;
    box.replaceChildren(
      el("div", { class: "ref-band-top" },
        el("span", {}, "Today’s board · " + titleCase(item)),
        el("strong", {}, rupees(band.low) + "–" + rupees(band.high) + " /" + (band.unit || "kg")),
      ),
      renderBandBar(band, isFinite(price) && price > 0 && unit === band.unit ? price : NaN, false),
      el("div", { class: "xs muted", style: "margin-top:6px" },
        n + (n === 1 ? " stall reporting" : " stalls reporting") + (band.fogApplied ? " · Fog-adjusted upper bound" : ""),
      ),
    );
    box.classList.remove("hidden");

    const med = Number(band.median);
    const outlier = isFinite(price) && price > 0 && unit === band.unit && n >= 2 && isFinite(med)
      && (price < med * 0.5 || price > med * 1.5);
    if (outlier) {
      $("preWarnText").textContent =
        `Double-check ${rupees(price)} /${unit}. Most stalls here report about ${rupees(med)} /${unit}.`;
      warn.classList.remove("hidden");
    } else {
      warn.classList.add("hidden");
    }
  }

  // ---------- Confirm ----------
  function openConfirm(transcript, extracted, typed) {
    state.transcript = transcript;
    $("heard").textContent = transcript;
    $("heardWrap").classList.toggle("hidden", !transcript);
    $("extractNote").classList.toggle("hidden", !!extracted || !!typed);
    const x = extracted || {};
    $("fItem").value = x.item || "";
    $("fPrice").value = x.price ?? "";
    $("fUnit").value = x.unit || "kg";
    $("fQty").value = x.qty ?? "";
    $("save").textContent = bi("Save", "save");
    $("save").disabled = false;
    setError("confirmErr", "confirmErrText", "");
    renderChips("fChips", "fItem", () => {
      const b = state.boardItems[normalizeItem($("fItem").value)];
      if (b && b.unit) $("fUnit").value = b.unit;
      updateRefPreview();
    });
    updateRefPreview();
    show("confirm");
    (x.item ? $("fPrice") : $("fItem")).focus();
  }

  $("fItem").addEventListener("input", () => { renderChips("fChips", "fItem"); updateRefPreview(); });
  $("fPrice").addEventListener("input", updateRefPreview);
  $("fUnit").addEventListener("change", updateRefPreview);
  $("pItem").addEventListener("input", () => renderChips("pChips", "pItem"));
  $("redo").onclick = () => enterSpeak();

  $("save").onclick = async () => {
    const item = normalizeItem($("fItem").value);
    const price = Number($("fPrice").value);
    const qtyRaw = $("fQty").value.trim();
    const qty = qtyRaw === "" ? null : Number(qtyRaw);
    if (!item || item.includes("#")) return setError("confirmErr", "confirmErrText", "Enter the item name.");
    if (!(price > 0)) return setError("confirmErr", "confirmErrText", "Enter a price above ₹0.");
    if (qty !== null && !(qty > 0)) return setError("confirmErr", "confirmErrText", "Quantity must be above 0, or leave it empty.");

    $("save").disabled = true;
    setError("confirmErr", "confirmErrText", "");
    try {
      const unit = $("fUnit").value;
      const res = await api("POST", "/prices", {
        marketId: market, stallId: state.stall, item, qty, unit,
        price, lang: state.lang, transcript: state.transcript,
      });
      if (res && res.band) state.boardItems[item] = res.band;
      state.lastSavedItem = item;
      showDone(item, price, unit, res);
    } catch (e) {
      setError("confirmErr", "confirmErrText", "Couldn't save: " + e.message);
      $("save").disabled = false;
    }
  };

  // ---------- Photo checks (Part 2 steps 3-4) ----------
  const MAX_PHOTO_PX = 1024;

  function shrinkPhoto(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, MAX_PHOTO_PX / Math.max(img.naturalWidth, img.naturalHeight));
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(img.naturalWidth * scale);
        canvas.height = Math.round(img.naturalHeight * scale);
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        URL.revokeObjectURL(url);
        canvas.toBlob(
          (b) => (b ? resolve({ blob: b, width: canvas.width, height: canvas.height }) : reject(new Error("couldn't read the photo"))),
          "image/jpeg",
          0.8,
        );
      };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("couldn't open the photo")); };
      img.src = url;
    });
  }

  function badgeSummary(b) {
    if (b.mode === "packaged") {
      const name = titleCase(b.item);
      if (b.expired) return { tone: "err", iconName: "circle-x", text: `${name}: expired (${b.expDate}). Do not sell.` };
      if (b.nearExpiry) return { tone: "warn", iconName: "triangle-alert", text: `${name}: ${b.label} (${b.expDate}).` };
      if (b.expDate) return { tone: "ok", iconName: "shield-check", text: `${name}: good until ${b.expDate}.` };
      return { tone: "warn", iconName: "package", text: `${name}: ${b.label || "couldn't read the expiry date. Try a closer, sharper photo."}` };
    }
    const grade = b.grade ? "Grade " + b.grade + " · " : "";
    const hrs = b.bestWithinHrs != null ? " Best within " + b.bestWithinHrs + " h." : "";
    const local = localName(b.item, state.lang.slice(0, 2));
    return {
      tone: b.grade === "C" ? "warn" : "ok",
      iconName: b.grade === "C" ? "triangle-alert" : "shield-check",
      text: `${titleCase(b.item)}${local ? " (" + local + ")" : ""}: ${grade}${b.label || "checked"}.${hrs}`,
    };
  }

  function startPhoto(mode) {
    if (state.busy) return;
    setError("photoErr", "photoErrText", "");
    const item = normalizeItem($("pItem").value);
    if (item.includes("#")) return setError("photoErr", "photoErrText", "Item name can't contain #.");
    if (mode === "produce" && !item) {
      $("pItem").focus();
      return setError("photoErr", "photoErrText", "Pick or type the item first (e.g. tomato), so the badge sits under the right price.");
    }
    const input = mode === "produce" ? $("photoFresh") : $("photoExpiry");
    input.value = "";
    input.click();
  }

  function photoBusy(on) {
    state.busy = on;
    $("checkFresh").disabled = $("scanExpiry").disabled = on;
  }

  function showPhotoPreview(blob, width, height, mode) {
    if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
    state.previewUrl = URL.createObjectURL(blob);
    $("photoThumb").src = state.previewUrl;
    $("photoPreviewTitle").textContent = mode === "packaged" ? "Packet label photo" : "Produce crate photo";
    $("photoPreviewSub").textContent = `${width}×${height} px · ${Math.max(1, Math.round(blob.size / 1024))} KB JPEG`;
    $("photoPreview").classList.remove("hidden");
  }

  async function sendPhoto(file, mode) {
    if (!file) return;
    photoBusy(true);
    $("photoResult").classList.add("hidden");
    $("photoAsk").classList.add("hidden");
    setError("photoErr", "photoErrText", "");
    try {
      setStatus("photoStatus", "Preparing photo…", true);
      const { blob, width, height } = await shrinkPhoto(file);
      showPhotoPreview(blob, width, height, mode);
      setStatus("photoStatus", "Uploading…", true);
      const up = await api("POST", "/upload-url", { kind: "image", contentType: "image/jpeg" });
      const put = await fetch(up.url, { method: "PUT", headers: { "Content-Type": up.contentType || "image/jpeg" }, body: blob });
      if (!put.ok) throw new Error("upload failed (" + put.status + ")");
      setStatus("photoStatus", "Checking photo… ~5–15 s", true);
      const item = normalizeItem($("pItem").value);
      await inspect({ item: item || null, imageKey: up.key, mode });
    } catch (e) {
      setError("photoErr", "photoErrText", "Sorry: " + e.message + ". Try again.");
      setStatus("photoStatus", "", false);
    } finally {
      photoBusy(false);
    }
  }

  async function inspect(req) {
    try {
      const res = await api("POST", "/inspect", { marketId: market, stallId: state.stall, ...req });
      const sum = badgeSummary(res.badge);
      $("photoResult").className = "note " + sum.tone;
      $("photoResultIcon").replaceChildren(icon(sum.iconName, { size: 18 }));
      $("photoResultText").textContent = sum.text + " Published to the board.";
      $("photoResult").classList.remove("hidden");
      setStatus("photoStatus", "", false);
    } catch (e) {
      if (e.status !== 409 || !e.data || !e.data.mismatch) throw e;
      setStatus("photoStatus", "", false);
      askMismatch(req, e.data.item, e.data.modelItem);
    }
  }

  function askMismatch(req, typed, seen) {
    const label = (x) => titleCase(x) + (localName(x, state.lang.slice(0, 2)) ? " (" + localName(x, state.lang.slice(0, 2)) + ")" : "");
    const choose = async (body) => {
      $("photoAsk").classList.add("hidden");
      photoBusy(true);
      setStatus("photoStatus", "Saving badge…", true);
      try {
        await inspect(body);
      } catch (e) {
        setError("photoErr", "photoErrText", "Sorry: " + e.message + ". Try again.");
        setStatus("photoStatus", "", false);
      } finally {
        photoBusy(false);
      }
    };
    const useSeen = el("button", { type: "button", class: "btn btn--primary" }, "Use " + label(seen));
    const keepTyped = el("button", { type: "button", class: "btn" }, "Keep " + label(typed));
    useSeen.onclick = () => { $("pItem").value = seen; renderChips("pChips", "pItem"); choose({ ...req, item: seen }); };
    keepTyped.onclick = () => choose({ ...req, item: typed, confirmMismatch: true });
    $("photoAsk").replaceChildren(
      icon("triangle-alert", { size: 18 }),
      el("div", { class: "note-body" },
        el("p", { style: "margin:0 0 10px;font-weight:600" }, `This photo looks like ${label(seen)}, not ${label(typed)}. Which item is it?`),
        el("div", { class: "btn-row" }, useSeen, keepTyped),
      ),
    );
    $("photoAsk").classList.remove("hidden");
  }

  $("checkFresh").onclick = () => startPhoto("produce");
  $("scanExpiry").onclick = () => startPhoto("packaged");
  $("photoFresh").onchange = (e) => sendPhoto(e.target.files[0], "produce");
  $("photoExpiry").onchange = (e) => sendPhoto(e.target.files[0], "packaged");

  // ---------- Evening flash clear (Part 3 step 1) ----------
  const DISCOUNTS = [20, 30];

  function renderDiscounts() {
    const box = $("cDiscounts");
    box.replaceChildren();
    for (const d of DISCOUNTS) {
      const chip = el("button", {
        type: "button",
        class: "chip" + (state.flashDiscount === d ? " on" : ""),
        "aria-pressed": state.flashDiscount === d ? "true" : "false",
      }, d + "% off");
      chip.onclick = () => { state.flashDiscount = d; renderDiscounts(); updateFlashPrice(); };
      box.append(chip);
    }
  }

  // Prefill the price from today's median x (1 - discount). The vendor can still edit it.
  function updateFlashPrice() {
    const item = normalizeItem($("cItem").value);
    const band = state.boardItems[item];
    const unit = $("cUnit").value;
    const med = band ? Number(band.median) : NaN;
    if (band && band.unit === unit && isFinite(med) && med > 0) {
      $("cPrice").value = Math.max(1, Math.round(med * (1 - state.flashDiscount / 100)));
      $("cPriceHint").textContent = `Typical today ${rupees(med)} /${unit} → ${state.flashDiscount}% off. You can change it.`;
    } else {
      $("cPriceHint").textContent = item ? "No board price for this item today. Enter your clearance price." : "";
    }
  }

  function onFlashItem() {
    const band = state.boardItems[normalizeItem($("cItem").value)];
    if (band && band.unit) $("cUnit").value = band.unit;
    updateFlashPrice();
  }

  function setFlashMode(mode) {
    state.mode = mode === "CLEARANCE" ? "CLEARANCE" : "NORMAL";
    $("flashCard").classList.toggle("hidden", state.mode !== "CLEARANCE");
  }

  $("cItem").addEventListener("input", () => { renderChips("cChips", "cItem", onFlashItem); onFlashItem(); });
  $("cUnit").addEventListener("change", updateFlashPrice);

  $("flashPost").onclick = async () => {
    if (state.flashBusy) return;
    const item = normalizeItem($("cItem").value);
    const price = Number($("cPrice").value);
    const qtyRaw = $("cQty").value.trim();
    const qty = qtyRaw === "" ? null : Number(qtyRaw);
    $("flashOk").classList.add("hidden");
    if (!item || item.includes("#")) return setError("flashErr", "flashErrText", "Enter the item name.");
    if (!(price > 0)) return setError("flashErr", "flashErrText", "Enter a clearance price above ₹0.");
    if (qty !== null && !(qty > 0)) return setError("flashErr", "flashErrText", "Quantity must be above 0, or leave it empty.");
    setError("flashErr", "flashErrText", "");

    state.flashBusy = true;
    $("flashPost").disabled = true;
    try {
      const unit = $("cUnit").value;
      const res = await api("POST", "/clearance", {
        marketId: market, stallId: state.stall, item, qty, unit, price, discountPct: state.flashDiscount,
      });
      $("flashOkText").textContent =
        `${titleCase(item)} · ${rupees(price)} /${unit} (${state.flashDiscount}% off) is on the live board.`
        + (res && res.notified ? " Email alert sent to subscribers." : "");
      $("flashOk").classList.remove("hidden");
    } catch (e) {
      if (e.status === 409) {
        setFlashMode("NORMAL");
        setError("speakErr", "speakErrText", "Evening clearance has ended for today.");
      } else {
        setError("flashErr", "flashErrText", "Couldn't post: " + e.message);
      }
    } finally {
      state.flashBusy = false;
      $("flashPost").disabled = false;
    }
  };

  // ---------- Done ----------
  function showDone(item, price, unit, res) {
    const local = LANGS[state.lang].saved;
    const localItem = localName(item, state.lang.slice(0, 2));
    $("doneTitle").textContent = "Saved" + (local ? " · " + local : "");
    $("savedMsg").textContent = `${titleCase(item)}${localItem ? " (" + localItem + ")" : ""} · ${rupees(price)} /${unit}`;

    const band = res && res.band;
    const warn = Boolean(res && res.priceWarning && band);
    $("warnMsgText").textContent = warn
      ? `Check this price? Most stalls here charge about ${rupees(band.median)} /${band.unit}. If it's wrong, record it again.`
      : "";
    $("warnMsg").classList.toggle("hidden", !warn);

    if (band) {
      const n = Number(band.n) || 0;
      $("doneBand").replaceChildren(
        el("div", { class: "ref-band-top" },
          el("span", {}, "Market today"),
          el("strong", {}, `${rupees(band.low)}–${rupees(band.high)} /${band.unit}`),
        ),
        renderBandBar(band, price, warn),
        el("div", { class: "xs muted", style: "margin-top:6px" },
          n + (n === 1 ? " stall reporting" : " stalls reporting") + (band.fogApplied ? " · Fog-adjusted upper bound" : ""),
        ),
      );
      $("doneBand").classList.remove("hidden");
    } else {
      $("doneBand").classList.add("hidden");
    }

    $("next").textContent = bi("Next price", "next");
    $("photoAfterSaveLabel").textContent = "Check freshness for " + titleCase(item);
    show("done");
  }

  $("next").onclick = () => enterSpeak();
  $("photoAfterSave").onclick = () => {
    enterSpeak(state.lastSavedItem);
    requestAnimationFrame(() => {
      const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      $("photoCard").scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
      $("pItem").focus();
    });
  };

  // ---------- Start ----------
  $("brandMark").replaceChildren(brandMark());
  const mq = encodeURIComponent(market);
  $("homeLink").href = "index.html?market=" + mq;
  $("boardLink").href = "board.html?market=" + mq;
  $("vendorNavLink").href = "vendor.html?market=" + mq;
  $("photoBoardLink").href = "board.html?market=" + mq;
  $("doneBoardLink").href = "board.html?market=" + mq;

  // Board data: today's bands (confirm-card reference + flash price) and the mode (Flash clear card).
  // Re-checked every 60 s so the card appears at 4 PM without a reload.
  function loadBoard() {
    return api("GET", "/board/" + mq)
      .then((d) => {
        $("market").textContent = (d.market && d.market.name) || market;
        for (const it of d.items || []) state.boardItems[it.item] = it;
        if (!$("confirm").classList.contains("hidden")) updateRefPreview();
        const wasOpen = state.mode === "CLEARANCE";
        setFlashMode(d.mode);
        if (!wasOpen && state.mode === "CLEARANCE" && !$("cPrice").value) updateFlashPrice();
      })
      .catch(() => { if ($("market").textContent === "Loading market…") $("market").textContent = market; });
  }
  loadBoard();
  setInterval(loadBoard, 60000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) loadBoard(); });

  if (state.lang && LANGS[state.lang] && state.stall) enterSpeak();
  else { renderSetup(); show("setup"); }
})();
