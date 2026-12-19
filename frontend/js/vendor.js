// Vendor page: pick language once -> tap mic -> speak -> Processing… -> confirm card -> save (CONTEXT.md section 7).
// Flow: POST /upload-url -> PUT audio to S3 -> POST /voice -> poll GET /voice/{jobId} -> confirm -> POST /prices.
(function () {
  const { api, marketId, titleCase, normalizeItem, fillItemList, localName } = window.MP;
  const market = marketId();
  const $ = (id) => document.getElementById(id);

  const MAX_RECORD_MS = 15000;   // auto-stop so a forgotten recording doesn't run on
  const MIN_RECORD_MS = 800;
  const POLL_MS = 2500;
  const POLL_TIMEOUT_MS = 120000;
  const SEED_STALLS = /^stall-0[1-6]$/; // used by scripts/seed.py (its --reset deletes them)

  // Key labels in English + the vendor's language.
  const LANGS = {
    "ta-IN": { name: "தமிழ் Tamil", speak: "தட்டி விலையைச் சொல்லுங்கள்", stop: "நிறுத்த தட்டவும்", wait: "செயலாக்கம்…", save: "சேமி", next: "அடுத்த விலை", saved: "சேமிக்கப்பட்டது", fresh: "புத்துணர்வு சோதனை", expiry: "காலாவதி தேதி" },
    "hi-IN": { name: "हिन्दी Hindi", speak: "टैप करें और दाम बोलें", stop: "रोकने के लिए टैप करें", wait: "प्रोसेस हो रहा है…", save: "सेव करें", next: "अगला दाम", saved: "सेव हो गया", fresh: "ताज़गी जाँचें", expiry: "एक्सपायरी देखें" },
    "te-IN": { name: "తెలుగు Telugu", speak: "నొక్కి ధర చెప్పండి", stop: "ఆపడానికి నొక్కండి", wait: "ప్రాసెస్ అవుతోంది…", save: "సేవ్ చేయండి", next: "తదుపరి ధర", saved: "సేవ్ అయింది", fresh: "తాజాదనం చూడండి", expiry: "గడువు తేదీ చూడండి" },
    "en-IN": { name: "English", speak: "", stop: "", wait: "", save: "", next: "", saved: "", fresh: "", expiry: "" },
  };
  const EXAMPLES = {
    "ta-IN": "e.g. “thakkali kilo muppadhu rooba”",
    "hi-IN": "e.g. “tamatar tees rupaye kilo”",
    "te-IN": "e.g. “tomato kilo muppai rupayalu”",
    "en-IN": "e.g. “tomato thirty rupees a kilo”",
  };

  // Both languages on one label: "Save · சேமி"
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
    transcript: "",
    busy: false,
  };

  function show(id) {
    for (const s of ["setup", "speak", "confirm", "done"]) $(s).classList.toggle("hidden", s !== id);
    window.scrollTo(0, 0);
  }

  function setError(id, msg) {
    $(id).textContent = msg || "";
    $(id).classList.toggle("hidden", !msg);
  }

  // ---------- Setup ----------
  function renderLangs() {
    const box = $("langs");
    box.replaceChildren();
    for (const [code, l] of Object.entries(LANGS)) {
      const b = document.createElement("button");
      b.textContent = l.name;
      b.className = code === state.lang ? "on" : "";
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
    if (!state.lang) return setError("setupErr", "Pick your language.");
    if (!stall || stall.includes("#")) return setError("setupErr", "Enter a stall name or number (no #).");
    if (SEED_STALLS.test(stall)) return setError("setupErr", "That name is reserved for demo data. Pick another.");
    setError("setupErr", "");
    state.stall = stall;
    localStorage.setItem("mp.lang", state.lang);
    localStorage.setItem("mp.stall", stall);
    enterSpeak();
  };

  $("changeSetup").onclick = () => { renderSetup(); show("setup"); };

  // ---------- Speak ----------
  function enterSpeak() {
    $("stallName").textContent = state.stall;
    $("langName").textContent = LANGS[state.lang].name;
    setMic("idle");
    setError("speakErr", "");
    $("status").textContent = "";
    $("micHint").textContent = EXAMPLES[state.lang] || "";
    fillItemList($("itemList"), state.lang);
    $("checkFresh").textContent = bi("📷 Check freshness", "fresh");
    $("scanExpiry").textContent = bi("📦 Scan expiry", "expiry");
    if (!window.MediaRecorder || !navigator.mediaDevices) {
      setError("speakErr", "This browser can't record audio. Use “Type the price instead”.");
      $("mic").disabled = true;
    }
    show("speak");
  }

  function setMic(mode) {
    const mic = $("mic");
    mic.classList.toggle("recording", mode === "recording");
    mic.classList.toggle("busy", mode === "busy");
    mic.disabled = mode === "busy";
    mic.textContent = mode === "recording" ? "⏹" : mode === "busy" ? "⏳" : "🎤";
    $("micLabel").textContent =
      mode === "recording" ? bi("Tap to stop", "stop") :
      mode === "busy" ? bi("Processing…", "wait") :
      bi("Tap and speak the price", "speak");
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
    setError("speakErr", "");
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      return setError("speakErr", "Microphone blocked. Allow the mic for this site, or type the price instead.");
    }
    const mimeType = pickMimeType();
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    state.recorder = rec;
    state.chunks = [];
    rec.ondataavailable = (e) => { if (e.data && e.data.size) state.chunks.push(e.data); };
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      const type = (rec.mimeType || mimeType || "audio/webm").split(";")[0];
      const blob = new Blob(state.chunks, { type });
      if (Date.now() - state.startedAt < MIN_RECORD_MS || blob.size < 1000) {
        setMic("idle");
        $("status").textContent = "Too short. Hold on a moment longer and speak the price.";
        return;
      }
      processAudio(blob, type);
    };
    rec.start();
    state.startedAt = Date.now();
    state.stopTimer = setTimeout(stopRecording, MAX_RECORD_MS);
    setMic("recording");
    $("status").textContent = "Listening…";
  }

  function stopRecording() {
    clearTimeout(state.stopTimer);
    if (state.recorder && state.recorder.state === "recording") state.recorder.stop();
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  async function processAudio(blob, type) {
    state.busy = true;
    setMic("busy");
    try {
      $("status").textContent = "Uploading…";
      const up = await api("POST", "/upload-url", { kind: "audio", contentType: type });
      // The PUT must send exactly the Content-Type that was signed (plain, without ;codecs=...).
      const put = await fetch(up.url, { method: "PUT", headers: { "Content-Type": up.contentType || type }, body: blob });
      if (!put.ok) throw new Error("upload failed (" + put.status + ")");

      $("status").textContent = "Processing… ~10–20 s";
      const { jobId } = await api("POST", "/voice", { marketId: market, stallId: state.stall, lang: state.lang, audioKey: up.key });

      const t0 = Date.now();
      let result;
      while (true) {
        await sleep(POLL_MS);
        result = await api("GET", "/voice/" + encodeURIComponent(jobId));
        if (result.status !== "IN_PROGRESS") break;
        const s = Math.round((Date.now() - t0) / 1000);
        $("status").textContent = "Processing… " + s + " s";
        if (Date.now() - t0 > POLL_TIMEOUT_MS) throw new Error("took too long");
      }
      if (result.status === "FAILED") throw new Error("couldn't understand the audio" + (result.reason ? " (" + result.reason + ")" : ""));
      openConfirm(result.transcript || "", result.extracted || null);
    } catch (e) {
      setError("speakErr", "Sorry: " + e.message + ". Try again, or type the price.");
      $("status").textContent = "";
      setMic("idle");
    } finally {
      state.busy = false;
    }
  }

  $("typeInstead").onclick = () => openConfirm("", null, true);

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
    setError("confirmErr", "");
    show("confirm");
    (x.item ? $("fPrice") : $("fItem")).focus();
  }

  $("redo").onclick = enterSpeak;

  $("save").onclick = async () => {
    const item = normalizeItem($("fItem").value);
    const price = Number($("fPrice").value);
    const qtyRaw = $("fQty").value.trim();
    const qty = qtyRaw === "" ? null : Number(qtyRaw);
    if (!item || item.includes("#")) return setError("confirmErr", "Enter the item name.");
    if (!(price > 0)) return setError("confirmErr", "Enter a price above ₹0.");
    if (qty !== null && !(qty > 0)) return setError("confirmErr", "Quantity must be above 0, or leave it empty.");

    $("save").disabled = true;
    setError("confirmErr", "");
    try {
      const res = await api("POST", "/prices", {
        marketId: market, stallId: state.stall, item, qty, unit: $("fUnit").value,
        price, lang: state.lang, transcript: state.transcript,
      });
      showDone(item, price, $("fUnit").value, res);
    } catch (e) {
      setError("confirmErr", "Couldn't save: " + e.message);
      $("save").disabled = false;
    }
  };

  // ---------- Photo checks (Part 2 steps 3-4) ----------
  // Pick/take a photo -> shrink to max 1024 px JPEG (saves upload time and Bedrock credits)
  // -> POST /upload-url -> PUT to S3 -> POST /inspect -> show the badge. The board shows it within 20 s.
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
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("couldn't read the photo"))), "image/jpeg", 0.8);
      };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("couldn't open the photo")); };
      img.src = url;
    });
  }

  function badgeText(b) {
    if (b.mode === "packaged") {
      const name = titleCase(b.item);
      if (b.expired) return "⛔ " + name + ": expired (" + b.expDate + "). Do not sell.";
      if (b.nearExpiry) return "⏳ " + name + ": " + b.label + " (" + b.expDate + ").";
      if (b.expDate) return "📦 " + name + ": good until " + b.expDate + ".";
      return "📦 " + name + ": couldn't read the expiry date. Try a closer, sharper photo of the date.";
    }
    const grade = b.grade ? "Grade " + b.grade + " · " : "";
    const hrs = b.bestWithinHrs != null ? " Best within " + b.bestWithinHrs + " h." : "";
    const local = localName(b.item, state.lang.slice(0, 2));
    return "🥬 " + titleCase(b.item) + (local ? " (" + local + ")" : "") + ": " + grade + (b.label || "checked") + "." + hrs;
  }

  function startPhoto(mode) {
    if (state.busy) return;
    setError("photoErr", "");
    const item = normalizeItem($("pItem").value);
    if (item.includes("#")) return setError("photoErr", "Item name can't contain #.");
    if (mode === "produce" && !item) {
      $("pItem").focus();
      return setError("photoErr", "Type the item first (e.g. tomato), so the badge goes under the right price.");
    }
    const input = mode === "produce" ? $("photoFresh") : $("photoExpiry");
    input.value = "";
    input.click();
  }

  function photoBusy(on) {
    state.busy = on;
    $("checkFresh").disabled = $("scanExpiry").disabled = on;
  }

  async function sendPhoto(file, mode) {
    if (!file) return;
    photoBusy(true);
    $("photoResult").classList.add("hidden");
    $("photoAsk").classList.add("hidden");
    setError("photoErr", "");
    try {
      $("photoStatus").textContent = "Preparing photo…";
      const blob = await shrinkPhoto(file);
      $("photoStatus").textContent = "Uploading…";
      const up = await api("POST", "/upload-url", { kind: "image", contentType: "image/jpeg" });
      const put = await fetch(up.url, { method: "PUT", headers: { "Content-Type": up.contentType || "image/jpeg" }, body: blob });
      if (!put.ok) throw new Error("upload failed (" + put.status + ")");
      $("photoStatus").textContent = "Checking… ~5–15 s";
      const item = normalizeItem($("pItem").value);
      await inspect({ item: item || null, imageKey: up.key, mode });
    } catch (e) {
      setError("photoErr", "Sorry: " + e.message + ". Try again.");
      $("photoStatus").textContent = "";
    } finally {
      photoBusy(false);
    }
  }

  // POST /inspect. If the photo looks like a different item (409), ask the vendor which one is right;
  // the server cached the model's answer, so the second call is quick and free.
  async function inspect(req) {
    try {
      const res = await api("POST", "/inspect", { marketId: market, stallId: state.stall, ...req });
      $("photoResult").textContent = badgeText(res.badge) + " It's on the board now.";
      $("photoResult").classList.remove("hidden");
      $("photoStatus").textContent = "";
    } catch (e) {
      if (e.status !== 409 || !e.data || !e.data.mismatch) throw e;
      $("photoStatus").textContent = "";
      askMismatch(req, e.data.item, e.data.modelItem);
    }
  }

  function askMismatch(req, typed, seen) {
    const { el } = window.MP;
    const label = (x) => titleCase(x) + (localName(x, state.lang.slice(0, 2)) ? " (" + localName(x, state.lang.slice(0, 2)) + ")" : "");
    const choose = async (body) => {
      $("photoAsk").classList.add("hidden");
      photoBusy(true);
      $("photoStatus").textContent = "Saving…";
      try {
        await inspect(body);
      } catch (e) {
        setError("photoErr", "Sorry: " + e.message + ". Try again.");
        $("photoStatus").textContent = "";
      } finally {
        photoBusy(false);
      }
    };
    const useSeen = el("button", { class: "primary" }, "Use " + label(seen));
    const keepTyped = el("button", {}, "Keep " + label(typed));
    useSeen.onclick = () => { $("pItem").value = seen; choose({ ...req, item: seen }); };
    keepTyped.onclick = () => choose({ ...req, item: typed, confirmMismatch: true });
    $("photoAsk").replaceChildren(
      el("p", {}, "🤔 This photo looks like " + label(seen) + ", not " + label(typed) + ". Which is it?"),
      el("div", { class: "row" }, useSeen, keepTyped),
    );
    $("photoAsk").classList.remove("hidden");
  }

  $("checkFresh").onclick = () => startPhoto("produce");
  $("scanExpiry").onclick = () => startPhoto("packaged");
  $("photoFresh").onchange = (e) => sendPhoto(e.target.files[0], "produce");
  $("photoExpiry").onchange = (e) => sendPhoto(e.target.files[0], "packaged");

  // ---------- Done ----------
  function showDone(item, price, unit, res) {
    const local = LANGS[state.lang].saved;
    $("savedMsg").textContent = "✅ Saved" + (local ? " · " + local : "") + ": " + titleCase(item) + " ₹" + price + " /" + unit;
    const band = res && res.band;
    $("bandMsg").textContent = band
      ? "Market today: ₹" + band.low + "–₹" + band.high + " /" + band.unit + " (" + band.n + (band.n === 1 ? " stall)" : " stalls)")
      : "";
    const warn = res && res.priceWarning && band;
    $("warnMsg").textContent = warn
      ? "⚠️ Check this price? Most stalls here charge about ₹" + band.median + " /" + band.unit + ". If it's wrong, record it again."
      : "";
    $("warnMsg").classList.toggle("hidden", !warn);
    $("next").textContent = bi("Next price", "next");
    show("done");
  }

  $("next").onclick = enterSpeak;

  // ---------- Start ----------
  $("boardLink").href = "board.html?market=" + encodeURIComponent(market);
  api("GET", "/board/" + encodeURIComponent(market))
    .then((d) => { $("market").textContent = (d.market && d.market.name) || market; })
    .catch(() => { $("market").textContent = market; });

  if (state.lang && LANGS[state.lang] && state.stall) enterSpeak();
  else { renderSetup(); show("setup"); }
})();
