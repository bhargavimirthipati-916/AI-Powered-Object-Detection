/* Smart Vision Assistant - browser side.
   Camera (getUserMedia), capture, calls to the Flask API, speech output (SpeechSynthesis)
   and voice commands (SpeechRecognition, only where the browser supports it). */
"use strict";

const $ = (id) => document.getElementById(id);
const MAX_CAPTURE_WIDTH = 1280;

const state = {
  stream: null,
  cameras: [],          // video input devices
  cameraIndex: 0,
  lastBlob: null,       // last captured / uploaded image
  lastResult: null,
  audioOn: true,
  recognition: null,
  listening: false,
  busy: false,
  lang: "en",           // answer / voice language: "en" or "te"
};

/* Short messages the browser itself speaks, in both languages. */
const UI_TEXT = {
  captured: { en: "Image captured.", te: "చిత్రం తీశాను." },
  needCamera: { en: "Start the camera first, or upload an image.", te: "ముందుగా కెమెరాను ప్రారంభించండి లేదా ఒక చిత్రాన్ని అప్‌లోడ్ చేయండి." },
  needImage: { en: "Please start the camera or upload an image first.", te: "దయచేసి ముందుగా కెమెరాను ప్రారంభించండి లేదా చిత్రాన్ని అప్‌లోడ్ చేయండి." },
  voiceOn: { en: "Voice assistant on. Say describe the scene, or read the text.", te: "వాయిస్ అసిస్టెంట్ ఆన్ అయింది. దృశ్యాన్ని వివరించు, లేదా అక్షరాలు చదువు అని చెప్పండి." },
  noBackend: { en: "Could not reach the assistant backend. Is the server running?", te: "అసిస్టెంట్ సర్వర్‌ను చేరుకోలేకపోయాను. సర్వర్ నడుస్తోందా?" },
  wrong: { en: "Something went wrong.", te: "ఏదో పొరపాటు జరిగింది." },
};
const ui = (key) => UI_TEXT[key][state.lang] || UI_TEXT[key].en;

/* ------------------------------------------------------------------ status */
function setStatus(which, text, cls) {
  $("st-" + which).textContent = text;
  const dot = $("dot-" + which);
  dot.classList.remove("on", "err");
  if (cls) dot.classList.add(cls);
}

function setMsg(id, text, isError = false) {
  const el = $(id);
  el.textContent = text;
  el.classList.toggle("error", isError);
}

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const h = await res.json();
    const parts = [];
    if (!h.detector.available) parts.push("detector missing");
    if (!h.ocr.available) parts.push("OCR missing");
    setStatus("backend", parts.length ? "running (" + parts.join(", ") + ")" : "connected", parts.length ? "err" : "on");
  } catch {
    setStatus("backend", "not reachable", "err");
  }
}

/* ------------------------------------------------------------------ speech output */
const TELUGU_RE = /[\u0C00-\u0C7F]/;
const langOf = (text) => (TELUGU_RE.test(text) ? "te" : "en");

/** Best installed voice for a language ("en" / "te"), or null. Online "Natural" voices
 *  (e.g. Microsoft Edge's Telugu voices) are preferred for Telugu, local voices for English. */
function voiceFor(lang) {
  if (!("speechSynthesis" in window)) return null;
  const voices = window.speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith(lang));
  if (!voices.length) return null;
  if (lang === "te") return voices.find((v) => /natural|online/i.test(v.name)) || voices[0];
  return voices.find((v) => v.localService && /en-(us|in|gb)/i.test(v.lang)) || voices[0];
}

/** Telugu needs a Telugu voice; without one we speak English rather than garble Telugu letters. */
function teluguVoiceAvailable() {
  return !!voiceFor("te");
}

function updateVoiceInfo() {
  const info = $("voice-name");
  if (!("speechSynthesis" in window)) {
    info.textContent = "This browser cannot speak results aloud.";
    return;
  }
  const v = voiceFor(state.lang);
  if (state.lang === "te" && !v) {
    info.textContent = "No Telugu voice found in this browser. Answers are shown in Telugu but spoken in English. " +
      "Microsoft Edge has online Telugu voices (Shruti, Mohan); they send the text to Microsoft's speech service.";
    info.classList.add("error");
  } else {
    info.classList.remove("error");
    info.textContent = v ? `Voice: ${v.name}${v.localService ? "" : " (online voice: text is sent to the browser's speech service)"}` : "";
  }
}

/** Speak a string or a list of {text, lang} segments (each segment uses a voice for its language). */
function speak(what, force = false) {
  if (!("speechSynthesis" in window)) return;
  if (!state.audioOn && !force) return;
  window.speechSynthesis.cancel();
  const segments = typeof what === "string" ? [{ text: what, lang: langOf(what) }] : what;
  for (const seg of segments) {
    if (!seg.text) continue;
    const u = new SpeechSynthesisUtterance(seg.text);
    const v = voiceFor(seg.lang);
    if (v) u.voice = v;
    u.lang = seg.lang === "te" ? "te-IN" : "en-US";
    u.rate = 1.0;
    window.speechSynthesis.speak(u);
  }
}

function stopSpeaking() {
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
}

/* ------------------------------------------------------------------ camera */
function cameraSupported() {
  return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
}

async function listCameras() {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    state.cameras = devices.filter((d) => d.kind === "videoinput");
  } catch {
    state.cameras = [];
  }
  const canSwitch = state.cameras.length > 1;
  $("btn-switch").disabled = !canSwitch || !state.stream;
  $("btn-switch").title = canSwitch ? "Switch to the next camera" : "Only one camera found on this device";
}

async function startCamera(deviceId) {
  if (!cameraSupported()) {
    setMsg("camera-msg", "This browser cannot open the camera here. Camera access needs Chrome/Edge on http://127.0.0.1 or an https address. You can still upload an image.", true);
    setStatus("camera", "unavailable", "err");
    return;
  }
  stopCamera(false);
  const video = deviceId
    ? { deviceId: { exact: deviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }
    : { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } };
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({ video, audio: false });
  } catch (err) {
    const reason = {
      NotAllowedError: "Camera permission was denied. Allow camera access in the browser's address bar and try again.",
      NotFoundError: "No camera was found on this device.",
      NotReadableError: "The camera is being used by another application.",
      OverconstrainedError: "That camera could not be opened.",
    }[err.name] || "Could not start the camera: " + err.message;
    setMsg("camera-msg", reason + " You can still upload an image.", true);
    setStatus("camera", "error", "err");
    speak(reason);
    return;
  }
  const v = $("video");
  v.srcObject = state.stream;
  await v.play().catch(() => {});
  $("viewer-empty").hidden = true;
  const track = state.stream.getVideoTracks()[0];
  const settings = track.getSettings();
  state.cameraIndex = Math.max(0, state.cameras.findIndex((c) => c.deviceId === settings.deviceId));
  await listCameras(); // labels become available after permission
  state.cameraIndex = Math.max(0, state.cameras.findIndex((c) => c.deviceId === settings.deviceId));
  setStatus("camera", "on", "on");
  setMsg("camera-msg", "Camera on: " + (track.label || "camera") + ".");
  $("btn-stop").disabled = false;
  $("btn-capture").disabled = false;
}

function stopCamera(announce = true) {
  if (state.stream) state.stream.getTracks().forEach((t) => t.stop());
  state.stream = null;
  $("video").srcObject = null;
  $("viewer-empty").hidden = false;
  $("btn-stop").disabled = true;
  $("btn-capture").disabled = true;
  $("btn-switch").disabled = true;
  if (announce) {
    setStatus("camera", "off");
    setMsg("camera-msg", "Camera stopped.");
  }
}

async function switchCamera() {
  if (state.cameras.length < 2) {
    setMsg("camera-msg", "Only one camera is available on this device.", true);
    return;
  }
  const next = (state.cameraIndex + 1) % state.cameras.length;
  await startCamera(state.cameras[next].deviceId);
}

/** Grab the current video frame as a JPEG blob. */
function captureFrame() {
  const v = $("video");
  if (!state.stream || !v.videoWidth) return Promise.resolve(null);
  const scale = Math.min(1, MAX_CAPTURE_WIDTH / v.videoWidth);
  const c = document.createElement("canvas");
  c.width = Math.round(v.videoWidth * scale);
  c.height = Math.round(v.videoHeight * scale);
  c.getContext("2d").drawImage(v, 0, 0, c.width, c.height);
  return new Promise((resolve) => c.toBlob(resolve, "image/jpeg", 0.85));
}

async function captureImage(announce = true) {
  const blob = await captureFrame();
  if (!blob) {
    setMsg("camera-msg", "Start the camera first, or upload an image.", true);
    if (announce) speak(ui("needCamera"));
    return null;
  }
  state.lastBlob = blob;
  await showSnapshot(blob, []);
  if (announce) {
    setMsg("camera-msg", "Image captured.");
    speak(ui("captured"));
  }
  return blob;
}

/** Image to analyse: a fresh frame if the camera is live, else the last capture/upload. */
async function currentImage() {
  if (state.stream) return captureImage(false);
  return state.lastBlob;
}

async function showSnapshot(blob, objects) {
  const bmp = await createImageBitmap(blob);
  const c = $("snapshot");
  c.width = bmp.width;
  c.height = bmp.height;
  const ctx = c.getContext("2d");
  ctx.drawImage(bmp, 0, 0);
  const lw = Math.max(2, Math.round(bmp.width / 300));
  ctx.lineWidth = lw;
  ctx.font = `${lw * 7}px Segoe UI, Arial`;
  for (const o of objects) {
    const [x1, y1, x2, y2] = o.box;
    ctx.strokeStyle = o.certain ? "#ffd400" : "#7dd3fc";
    ctx.setLineDash(o.certain ? [] : [lw * 3, lw * 2]);
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
    const label = `${o.label} ${Math.round(o.confidence * 100)}%`;
    const tw = ctx.measureText(label).width + lw * 2;
    ctx.setLineDash([]);
    ctx.fillStyle = "rgba(0,0,0,.75)";
    ctx.fillRect(x1, Math.max(0, y1 - lw * 9), tw, lw * 9);
    ctx.fillStyle = "#fff";
    ctx.fillText(label, x1 + lw, Math.max(lw * 7, y1 - lw * 2));
  }
  $("snap-box").hidden = false;
}

/* ------------------------------------------------------------------ API */
const IMAGE_TASKS = new Set(["describe", "read", "hazards"]);

async function assist(task, query = "") {
  if (state.busy) return;
  const form = new FormData();
  if (task) form.append("task", task);
  form.append("lang", state.lang);
  if (query) form.append("query", query);
  const blob = await currentImage();
  if (blob) form.append("image", blob, "capture.jpg");
  else if (IMAGE_TASKS.has(task)) {
    showAnswer(ui("needImage"));
    speak(ui("needImage"));
    return;
  }
  setBusy(true);
  try {
    const res = await fetch("/api/assist", { method: "POST", body: form });
    const data = await res.json();
    if (data.answer === undefined) {
      showAnswer(data.error || ui("wrong"));
      speak(data.error || ui("wrong"));
      return;
    }
    renderResult(data);
    if (blob) await showSnapshot(blob, data.objects || []);
    // Telugu answer needs a Telugu voice; otherwise speak the English version.
    if (state.lang === "te" && !teluguVoiceAvailable()) speak(data.answer);
    else speak(data.speech || data.answer);
  } catch (err) {
    showAnswer(ui("noBackend"));
    speak(ui("noBackend"));
    setStatus("backend", "not reachable", "err");
  } finally {
    setBusy(false);
  }
}

function setBusy(b) {
  state.busy = b;
  $("busy").hidden = !b;
  ["btn-describe", "btn-read", "btn-hazards"].forEach((id) => ($(id).disabled = b));
}

/* ------------------------------------------------------------------ rendering */
function showAnswer(text, english = "") {
  const a = $("answer");
  a.textContent = text;
  a.lang = langOf(text);
  $("answer-en").textContent = english ? "English: " + english : "";
  $("answer-en").hidden = !english;
}

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function renderResult(d) {
  state.lastResult = d;
  const te = d.lang === "te";
  showAnswer(te ? d.answer_te : d.answer, te ? d.answer : "");

  const hz = $("hazards");
  hz.replaceChildren(...(d.hazards || []).map((h) => {
    const li = el("li", te && h.message_te ? h.message_te : h.message, h.level);
    if (te && h.message_te) li.lang = "te";
    return li;
  }));
  $("hazards-box").hidden = !(d.hazards && d.hazards.length);

  const ob = $("objects");
  ob.replaceChildren(...(d.objects || []).map((o) => {
    const tr = el("tr");
    tr.append(
      el("td", (o.certain ? "" : "possibly ") + o.label, o.certain ? "" : "uncertain"),
      el("td", Math.round(o.confidence * 100) + "%" + (o.certain ? "" : " (low)")),
      el("td", o.position + (o.large_in_view ? ", large in view" : "")),
    );
    return tr;
  }));
  $("objects-box").hidden = !(d.objects && d.objects.length);

  if (d.text) {
    $("ocr-text").textContent = d.text.full || "(no readable text found)";
    $("text-box").hidden = false;
    $("btn-read-aloud").disabled = !d.text.full;
  } else {
    $("text-box").hidden = true;
  }

  const g = $("guidance");
  g.replaceChildren(...(d.guidance || []).map((p) => {
    const div = el("div");
    const head = el("p");
    const useTe = te && p.text_te;
    head.append(el("strong", (useTe ? p.title_te : p.title) + " — " + p.section));
    const body = el("p", useTe ? p.text_te : p.text);
    if (useTe) body.lang = "te";
    div.append(head, body);
    return div;
  }));
  $("guidance-box").hidden = !(d.guidance && d.guidance.length);

  const tr = $("trace");
  tr.replaceChildren(...(d.trace || []).map((t) => {
    let s = `${t.agent}: ${t.action} — ${t.detail}`;
    if (t.reason) s += ` (why: ${t.reason})`;
    if (t.plan_change) s += ` → plan changed: ${t.plan_change}`;
    if (t.ms !== undefined) s += ` [${t.ms} ms]`;
    return el("li", s);
  }));
  $("trace-steps").textContent = `${d.steps_used} of max ${d.max_steps} tool steps, intent: ${d.intent}, ${d.total_ms} ms`;
  const sf = $("safety");
  sf.replaceChildren(
    ...(d.safety.checks || []).map((c) => el("li", `${c.passed ? "✓" : "✗"} ${c.rule}: ${c.detail}`, c.passed ? "" : "fail")),
    ...(d.safety.removed || []).map((r) => el("li", `removed: “${r.sentence}” (${r.reason})`, "fail")),
  );
  $("trace-box").hidden = false;
}

function clearResults() {
  stopSpeaking();
  showAnswer("No result yet.");
  ["hazards-box", "objects-box", "text-box", "guidance-box", "trace-box", "snap-box"].forEach((id) => ($(id).hidden = true));
  state.lastResult = null;
}

/* ------------------------------------------------------------------ voice commands */
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;

function handleCommand(raw) {
  const text = raw.toLowerCase().trim();
  setMsg("voice-msg", `Heard: “${raw}”`);
  // Telugu commands handled in the browser (the rest go to the orchestrator, which knows Telugu too)
  if (/(వినడం ఆపు|వాయిస్ ఆపు|వినడం ఆపండి)/.test(text)) {
    stopVoice();
    return;
  }
  if (/(ఆపు|ఆగు|ఆపండి|ఆగండి|నిశ్శబ్దం|స్టాప్)/.test(text) && text.length < 30) {
    stopSpeaking();
    return;
  }
  if (/\b(stop|end)\b.*\b(listening|voice)\b/.test(text)) {
    stopVoice();
    return;
  }
  if (/\bstop (speaking|talking|reading)\b|^(stop|quiet|silence|be quiet)$/.test(text)) {
    stopSpeaking();
    return;
  }
  if (window.speechSynthesis && window.speechSynthesis.speaking) return; // ignore our own voice
  if (/\b(capture|take)\b.*\b(image|picture|photo)\b|^capture/.test(text) ||
      /(ఫోటో|చిత్రం|ఫొటో).*(తీయి|తీయండి|తీసుకో|తీ)|క్యాప్చర్/.test(text)) {
    captureImage();
    return;
  }
  // Everything else goes to the agent orchestrator, which decides what to run.
  assist(null, raw);
}

function startVoice() {
  if (!SpeechRec) return;
  const r = new SpeechRec();
  r.lang = state.lang === "te" ? "te-IN" : "en-US";
  r.continuous = true;
  r.interimResults = false;
  r.onresult = (e) => {
    const res = e.results[e.results.length - 1];
    if (res.isFinal) handleCommand(res[0].transcript);
  };
  r.onerror = (e) => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      setMsg("voice-msg", "Microphone permission denied. Use the buttons or keyboard instead.", true);
      stopVoice();
    } else if (e.error === "network") {
      setMsg("voice-msg", "Voice recognition needs the browser's online speech service, which is not reachable. Use the buttons instead.", true);
      stopVoice();
    } else if (e.error !== "no-speech" && e.error !== "aborted") {
      setMsg("voice-msg", "Voice error: " + e.error, true);
    }
  };
  r.onend = () => {
    if (state.listening) {
      try { r.start(); } catch { /* already started */ }
    }
  };
  state.recognition = r;
  state.listening = true;
  try {
    r.start();
  } catch (err) {
    setMsg("voice-msg", "Could not start voice recognition: " + err.message, true);
    state.listening = false;
    return;
  }
  setStatus("voice", "listening", "on");
  $("btn-voice-start").disabled = true;
  $("btn-voice-stop").disabled = false;
  speak(ui("voiceOn"));
}

function stopVoice() {
  state.listening = false;
  if (state.recognition) state.recognition.stop();
  state.recognition = null;
  if (SpeechRec) setStatus("voice", "off");
  $("btn-voice-start").disabled = !SpeechRec;
  $("btn-voice-stop").disabled = true;
}

/* ------------------------------------------------------------------ settings + wiring */
function applySettings() {
  const hc = localStorage.getItem("sva-contrast") === "1";
  const audio = localStorage.getItem("sva-audio") !== "0";
  state.lang = localStorage.getItem("sva-lang") === "te" ? "te" : "en";
  $("sel-lang").value = state.lang;
  document.body.classList.toggle("high-contrast", hc);
  $("tg-contrast").checked = hc;
  $("tg-audio").checked = audio;
  state.audioOn = audio;
}

async function onUpload(e) {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
    setMsg("camera-msg", "Please choose a JPG, PNG or WEBP image.", true);
    return;
  }
  if (state.stream) stopCamera();
  state.lastBlob = file;
  await showSnapshot(file, []);
  setMsg("camera-msg", `Image loaded: ${file.name}. Now press Describe Scene, Read Text or Check Hazards.`);
}

function init() {
  applySettings();
  checkHealth();
  setInterval(checkHealth, 15000);

  if (!cameraSupported()) {
    setStatus("camera", "unavailable", "err");
    $("btn-start").disabled = true;
    setMsg("camera-msg", "Camera access is not available here (needs Chrome/Edge on http://127.0.0.1 or https). Use Upload Image.", true);
  }
  if (!SpeechRec) {
    setStatus("voice", "not supported", "err");
    $("btn-voice-start").disabled = true;
    setMsg("voice-msg", "This browser does not support voice commands. Use the buttons or keyboard shortcuts. Spoken results still work.");
  }
  if (!("speechSynthesis" in window)) {
    $("tg-audio").disabled = true;
    setMsg("voice-msg", "This browser cannot speak results aloud; results are shown as text.", true);
  }

  $("btn-start").onclick = () => startCamera();
  $("btn-stop").onclick = () => stopCamera();
  $("btn-switch").onclick = switchCamera;
  $("btn-capture").onclick = () => captureImage();
  $("file-input").onchange = onUpload;
  $("btn-describe").onclick = () => assist("describe");
  $("btn-read").onclick = () => assist("read");
  $("btn-hazards").onclick = () => assist("hazards");
  $("ask-form").onsubmit = (e) => {
    e.preventDefault();
    const q = $("ask-input").value.trim();
    if (q) assist(null, q);
  };
  $("btn-voice-start").onclick = startVoice;
  $("btn-voice-stop").onclick = stopVoice;
  $("btn-stop-speaking").onclick = stopSpeaking;
  $("btn-read-aloud").onclick = () => {
    const t = state.lastResult && state.lastResult.text && state.lastResult.text.full;
    if (t) speak(t, true); // spoken in the text's own language
  };
  $("btn-clear").onclick = clearResults;
  $("sel-lang").onchange = (e) => {
    localStorage.setItem("sva-lang", e.target.value);
    applySettings();
    updateVoiceInfo();
    if (state.listening) {  // restart recognition in the new language
      stopVoice();
      startVoice();
    }
  };
  if ("speechSynthesis" in window) {
    window.speechSynthesis.onvoiceschanged = updateVoiceInfo;
    updateVoiceInfo();
  }
  $("tg-contrast").onchange = (e) => {
    localStorage.setItem("sva-contrast", e.target.checked ? "1" : "0");
    applySettings();
  };
  $("tg-audio").onchange = (e) => {
    localStorage.setItem("sva-audio", e.target.checked ? "1" : "0");
    applySettings();
    if (!e.target.checked) stopSpeaking();
  };

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
    const k = e.key.toLowerCase();
    const actions = {
      d: () => assist("describe"), r: () => assist("read"), h: () => assist("hazards"),
      c: () => captureImage(), s: stopSpeaking,
      v: () => (state.listening ? stopVoice() : startVoice()),
    };
    if (actions[k]) {
      e.preventDefault();
      actions[k]();
    }
  });
}

document.addEventListener("DOMContentLoaded", init);
