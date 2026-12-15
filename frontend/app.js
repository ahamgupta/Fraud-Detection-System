const API_BASE = "http://127.0.0.1:8000";
let FEATURES = [];
const $ = (id) => document.getElementById(id);
function showError(msg) {
  const el = $("error");
  el.textContent = msg;
  el.classList.toggle("hidden", !msg);
}
async function init() {
  try {
    const h = await fetch(`${API_BASE}/health`).then((r) => r.json());
    const st = $("status");
    st.textContent = h.model_loaded ? "online, model loaded" : "online, MODEL NOT LOADED";
    st.className = "badge " + (h.model_loaded ? "ok" : "bad");
    if (!h.model_loaded) return showError("Put model files in backend/model/ and restart the backend.");
    const meta = await fetch(`${API_BASE}/meta`).then((r) => r.json());
    FEATURES = meta.feature_names;
    buildForm();
  } catch (e) {
    const st = $("status");
    st.textContent = "offline";
    st.className = "badge bad";
    showError("Cannot reach backend at " + API_BASE + ". Is uvicorn running?");
  }
}
function buildForm() {
  const box = $("fields");
  box.innerHTML = "";
  FEATURES.forEach((name) => {
    const wrap = document.createElement("div");
    wrap.className = "field";
    wrap.innerHTML = `<label for="f_${name}">${name}</label><input id="f_${name}" type="number" step="any" value="0" />`;
    box.appendChild(wrap);
  });
}
function setValues(values) {
  FEATURES.forEach((n, i) => { $("f_" + n).value = values[i] ?? 0; });
}
$("fillCsv").addEventListener("click", () => {
  if (!FEATURES.length) return showError("Backend not ready yet.");
  const parts = $("csvRow").value.split(",").map((s) => parseFloat(s.trim().replace(/"/g, "")));
  if (parts.length < FEATURES.length || parts.slice(0, FEATURES.length).some(Number.isNaN)) {
    return showError(`Need at least ${FEATURES.length} numeric values.`);
  }
  showError("");
  setValues(parts.slice(0, FEATURES.length));
});
$("fillRandom").addEventListener("click", () => {
  if (!FEATURES.length) return showError("Backend not ready yet.");
  const vals = FEATURES.map((n) => {
    if (n === "Time") return Math.floor(Math.random() * 172000);
    if (n === "Amount") return +(Math.random() * 300).toFixed(2);
    return +(Math.random() * 4 - 2).toFixed(4);
  });
  setValues(vals);
});
$("clearBtn").addEventListener("click", () => {
  if (FEATURES.length) setValues(FEATURES.map(() => 0));
  $("result").classList.add("hidden");
  showError("");
});
$("predictBtn").addEventListener("click", async () => {
  showError("");
  if (!FEATURES.length) return showError("Backend not ready. Start uvicorn and refresh this page.");
  const payload = {};
  for (const n of FEATURES) {
    const v = parseFloat($("f_" + n).value);
    if (Number.isNaN(v)) return showError(`Invalid number in ${n}`);
    payload[n] = v;
  }
  const btn = $("predictBtn");
  btn.disabled = true;
  try {
    const res = await fetch(`${API_BASE}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail));
    renderResult(data);
  } catch (e) {
    showError("Prediction failed: " + e.message);
  } finally {
    btn.disabled = false;
  }
});
function renderResult(d) {
  $("result").classList.remove("hidden");
  const v = $("verdict");
  v.textContent = d.label;
  v.className = "verdict " + (d.is_fraud ? "fraud" : "safe");
  $("prob").textContent = (d.probability * 100).toFixed(3) + " %";
  $("thr").textContent = d.threshold.toFixed(4);
  $("mname").textContent = d.model_name;
  $("barFill").style.width = Math.min(100, d.probability * 100) + "%";
  $("barFill").style.background = d.is_fraud ? "#ef4444" : "#22c55e";
  $("barThr").style.left = Math.min(100, d.threshold * 100) + "%";
}
init();