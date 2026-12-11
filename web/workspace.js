const field = (id) => document.getElementById(id);
const form = field("issue");
const submit = field("submit");
const names = { triage: "Issue triage", classification: "Classification evaluation", retrieval: "Retrieval evaluation", cases: "Cases & limitations" };
function navigate() {
  const page = location.hash.slice(1);
  const active = Object.hasOwn(names, page) ? page : "triage";
  document.querySelectorAll(".page").forEach((element) => { element.hidden = element.id !== `page-${active}`; });
  document.querySelectorAll("[data-page]").forEach((link) => {
    const selected = link.dataset.page === active;
    link.classList.toggle("active", selected);
    if (selected) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  });
  field("breadcrumb").textContent = names[active];
  if (active === "classification") loadMetrics();
}
window.addEventListener("hashchange", navigate);
navigate();
const theme = field("theme");
let preferredTheme = "light";
try { preferredTheme = localStorage.getItem("issuelens-theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"); } catch { /* Storage may be disabled. */ }
function applyTheme(value) {
  document.documentElement.dataset.theme = value;
  theme.setAttribute("aria-label", value === "dark" ? "Switch to light mode" : "Switch to dark mode");
  theme.querySelector("span").textContent = value === "dark" ? "Light mode" : "Dark mode";
  theme.firstChild.textContent = value === "dark" ? "☀ " : "☾ ";
}
applyTheme(preferredTheme);
theme.addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  try { localStorage.setItem("issuelens-theme", next); } catch { /* Theme still works for this page. */ }
});
field("example").addEventListener("click", () => {
  field("title").value = "Does a React Fragment add a wrapper node?";
  field("description").value = "";
  field("title").focus();
});
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submit.disabled = true;
  field("error").textContent = "";
  field("report").hidden = true;
  field("status").textContent = "Analyzing issue…";
  try {
    const response = await fetch("/api/triage", { method: "POST", headers: { "Content-Type": "application/json" }, signal: AbortSignal.timeout(8000), body: JSON.stringify({ title: field("title").value, description: field("description").value }) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Triage failed.");
    field("status").textContent = result.evidence
      ? "Documentation evidence found."
      : result.related_documents.length
        ? "Possible documentation matches found. Review their relevance before making a decision."
        : "No documentation matches found. Maintainer review is needed.";
    field("label").textContent = result.label;
    field("evidence").hidden = !result.evidence;
    if (result.evidence) {
      field("excerpt").textContent = result.evidence.excerpt;
      field("source").href = result.evidence.source;
      field("license").href = result.evidence.license_url;
    }
    field("related").replaceChildren();
    field("related-section").hidden = result.related_documents.length === 0;
    result.related_documents.forEach((document) => {
      const item = window.document.createElement("li");
      const link = window.document.createElement("a");
      link.href = document.source;
      link.textContent = document.excerpt;
      item.append(link);
      field("related").append(item);
    });
    field("report").hidden = false;
  } catch (error) {
    field("status").textContent = "No result available.";
    field("error").textContent = error.name === "TimeoutError" ? "The request timed out. Try again." : error.message;
  } finally { submit.disabled = false; }
});
let loadSequence = 0;
async function loadMetrics() {
  const sequence = ++loadSequence;
  const split = field("split").value;
  try {
    const responses = await Promise.all([fetch(`/results/baselines-${split}.json`), fetch(`/results/lora-${split}.json`)]);
    if (responses.some((response) => !response.ok)) throw new Error("Recorded results unavailable.");
    const [baseline, lora] = await Promise.all(responses.map((response) => response.json()));
    if (sequence !== loadSequence) return;
    const rows = [["Keyword rules", baseline.rules], ["TF-IDF + logistic regression", baseline.tfidf_logistic], ["BERT-tiny + LoRA", lora.evaluation || lora.validation]];
    const container = field("model-results");
    container.replaceChildren();
    rows.forEach(([name, metrics]) => {
      const value = metrics.overall["macro avg"]["f1-score"];
      const row = document.createElement("div"); row.className = "model-row";
      const title = document.createElement("strong"); title.textContent = name;
      const meter = document.createElement("div"); meter.className = "meter";
      const fill = document.createElement("span"); fill.style.width = `${Math.round(value * 100)}%`; meter.append(fill);
      const score = document.createElement("b"); score.textContent = value.toFixed(3);
      row.append(title, meter, score); container.append(row);
    });
  } catch { if (sequence === loadSequence) field("model-results").textContent = "Recorded results could not be loaded."; }
}
field("split").addEventListener("change", loadMetrics);
