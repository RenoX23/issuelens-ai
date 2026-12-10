const field = (id) => document.getElementById(id);
const form = field("issue");
const submit = field("submit");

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
    const response = await fetch("/api/triage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: AbortSignal.timeout(8000),
      body: JSON.stringify({
        title: field("title").value,
        description: field("description").value,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Triage failed.");
    field("status").textContent = result.evidence
      ? "Documentation evidence found."
      : "Abstained. The selected React documentation does not support a brief for this issue.";
    field("label").textContent = result.label;
    field("evidence").hidden = !result.evidence;
    if (result.evidence) {
      field("excerpt").textContent = result.evidence.excerpt;
      field("source").href = result.evidence.source;
      field("license").href = result.evidence.license_url;
    }
    field("report").hidden = false;
  } catch (error) {
    field("status").textContent = "No result available.";
    field("error").textContent = error.name === "TimeoutError"
      ? "The request timed out. Try again."
      : error.message;
  } finally {
    submit.disabled = false;
  }
});
