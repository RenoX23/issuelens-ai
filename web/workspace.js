const field = (id) => document.getElementById(id);
const names = {
  triage: "Issue triage",
  classification: "Classification evaluation",
  retrieval: "Retrieval evaluation",
  cases: "Cases & limitations",
};
const examples = {
  fragment: ["Does a React Fragment add a wrapper node?", ""],
  effect: ["Why does useEffect run twice?", "My React app calls the effect twice when Strict Mode is enabled."],
  pods: ["The pods are failing", "Errors are coming."],
};
let metricsRequest = 0;
let triageRequest = 0;

function setMenu(open) {
  field("menu").setAttribute("aria-expanded", String(open));
  field("navigation").classList.toggle("open", open);
}

function navigate(focusHeading = false) {
  const requested = location.hash.slice(1);
  const active = Object.hasOwn(names, requested) ? requested : "triage";
  document.querySelectorAll(".page").forEach((page) => {
    page.hidden = page.id !== `page-${active}`;
  });
  document.querySelectorAll("[data-page]").forEach((link) => {
    const selected = link.dataset.page === active;
    link.classList.toggle("active", selected);
    if (selected) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  document.title = `${names[active]} · IssueLens`;
  setMenu(false);
  if (focusHeading) {
    const heading = field(`page-${active}`).querySelector("h1");
    heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
  if (active === "classification") loadMetrics();
}

field("menu").addEventListener("click", () => {
  setMenu(field("menu").getAttribute("aria-expanded") !== "true");
});
field("navigation").addEventListener("click", (event) => {
  if (event.target.closest("[aria-current=page]")) {
    setMenu(false);
    field("content").focus();
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && field("menu").getAttribute("aria-expanded") === "true") {
    setMenu(false);
    field("menu").focus();
  }
});
field("skip-link").addEventListener("click", (event) => {
  event.preventDefault();
  field("content").focus();
});
window.addEventListener("hashchange", () => navigate(true));

const themeKey = "issuelens-theme";
function applyTheme(value) {
  document.documentElement.dataset.theme = value;
  const target = value === "dark" ? "light" : "dark";
  field("theme").setAttribute("aria-label", `Switch to ${target} mode`);
  field("theme").querySelector("span").textContent = target === "dark" ? "Dark mode" : "Light mode";
}
let theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
try {
  const saved = localStorage.getItem(themeKey);
  if (saved === "light" || saved === "dark") theme = saved;
} catch { /* Storage is optional. */ }
applyTheme(theme);
field("theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  try { localStorage.setItem(themeKey, next); } catch { /* Keep the session choice. */ }
});

function resetAssessment() {
  triageRequest++;
  field("assessment").hidden = true;
  field("notebook").hidden = false;
  field("error").textContent = "";
  field("submit").disabled = false;
}
function loadExample(key) {
  resetAssessment();
  field("sample").value = key;
  [field("title").value, field("description").value] = examples[key];
}
["title", "description"].forEach((id) => field(id).addEventListener("input", resetAssessment));
field("example").addEventListener("click", () => {
  loadExample(field("sample").value);
  field("title").focus();
});
document.querySelectorAll("[data-case]").forEach((button) => {
  button.addEventListener("click", () => {
    loadExample(button.dataset.case);
    history.pushState(null, "", "#triage");
    navigate();
    field("title").focus();
  });
});

function showPassages(passages) {
  const list = field("related");
  list.replaceChildren();
  field("related-section").hidden = passages.length === 0;
  for (const passage of passages) {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = passage.source;
    const url = new URL(passage.source);
    const filename = decodeURIComponent(url.pathname.split("/").pop());
    link.textContent = `${filename.replace(/\.mdx?$/, "")} · ${url.hash.slice(1)} ↗`;
    const excerpt = document.createElement("p");
    excerpt.textContent = passage.excerpt;
    item.append(link, excerpt);
    list.append(item);
  }
}
field("issue").addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = ++triageRequest;
  field("submit").disabled = true;
  field("error").textContent = "";
  field("notebook").hidden = true;
  field("assessment").hidden = false;
  field("report").hidden = true;
  field("status").textContent = "Analyzing issue…";
  try {
    const response = await fetch("/api/triage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: AbortSignal.timeout(8000),
      body: JSON.stringify({ title: field("title").value, description: field("description").value }),
    });
    const result = await response.json();
    if (request !== triageRequest) return;
    if (!response.ok) throw new Error(result.detail || "Triage failed.");
    field("label").textContent = result.label;
    field("evidence").hidden = !result.evidence;
    if (result.evidence) {
      field("excerpt").textContent = result.evidence.excerpt;
      field("source").href = result.evidence.source;
      field("license").href = result.evidence.license_url;
    }
    showPassages(result.related_documents);
    field("status").textContent = result.evidence
      ? "Documentation evidence found."
      : result.related_documents.length
        ? "Possible matches found. The issue needs human review before a source can support an answer."
        : "No documentation matches found. The suggested type still needs maintainer review.";
    field("report").hidden = false;
    if (matchMedia("(max-width: 680px)").matches && !field("page-triage").hidden) {
      field("result-title").focus();
    }
  } catch (error) {
    if (request !== triageRequest) return;
    field("status").textContent = "No result available.";
    field("error").textContent = error.name === "TimeoutError" ? "The request timed out. Try again." : error.message;
  } finally {
    if (request === triageRequest) field("submit").disabled = false;
  }
});

async function loadMetrics() {
  const request = ++metricsRequest;
  const split = field("split").value;
  const measure = field("measure").value;
  const container = field("model-results");
  container.textContent = "Loading recorded results…";
  try {
    const [baseline, lora] = await Promise.all(["baselines", "lora"].map(async (kind) => {
      const response = await fetch(`/results/${kind}-${split}.json`, { signal: AbortSignal.timeout(8000) });
      if (!response.ok) throw new Error("Missing result");
      return response.json();
    }));
    if (request !== metricsRequest) return;
    const models = [
      ["Keyword rules", baseline.rules],
      ["TF-IDF + logistic regression", baseline.tfidf_logistic],
      ["BERT-tiny + LoRA", lora.evaluation || lora.validation],
    ];
    container.replaceChildren();
    for (const [name, metrics] of models) {
      const value = metrics.overall[measure]["f1-score"];
      const row = document.createElement("div");
      row.className = "model-row";
      const label = document.createElement("strong");
      label.textContent = name;
      const score = document.createElement("b");
      score.textContent = value.toFixed(3);
      const bar = document.createElement("progress");
      bar.max = 1;
      bar.value = value;
      bar.setAttribute("aria-hidden", "true");
      row.append(label, score, bar);
      container.append(row);
    }
  } catch {
    if (request === metricsRequest) container.textContent = "Recorded results could not be loaded. Select a split to retry.";
  }
}
field("split").addEventListener("change", loadMetrics);
field("measure").addEventListener("change", loadMetrics);
navigate();
