// Admin dashboard. The key is kept in this page's memory only, so closing the tab forgets it.
const $ = (id) => document.getElementById(id);
const money = (x) => "$" + Math.round(x).toLocaleString("en-US");
const percent = (x) => (100 * x).toFixed(1) + "%";
let key = "", nextId = null;

async function get(path) {
  const response = await fetch(path, { headers: { "X-Admin-Key": key } });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || "Something went wrong. Please try again.");
  return body;
}

// textContent, never innerHTML, so saved data can't inject markup.
function addRow(table, cells) {
  const row = table.tBodies[0].insertRow();
  for (const [text, className] of cells) {
    const cell = row.insertCell();
    cell.textContent = text;
    if (className) cell.className = className;
  }
}

function showCards(summary) {
  $("cards").textContent = "";
  const total = Object.values(summary).reduce((sum, g) => sum + g.count, 0);
  const cards = [["All decisions", total, ""]];
  for (const name of ["APPROVE", "CONDITIONAL", "REJECT"]) {
    const group = summary[name];
    if (group) cards.push([`${name.toLowerCase()}, average risk ${percent(group.avg_prob_default)}`, group.count, name]);
  }
  for (const [label, value, className] of cards) {
    const card = document.createElement("div");
    const number = document.createElement("b");
    const caption = document.createElement("span");
    card.className = "card";
    number.textContent = value.toLocaleString("en-US");
    number.className = className;
    caption.textContent = label;
    card.append(number, caption);
    $("cards").append(card);
  }
}

function showDrift(report) {
  const ready = report.features.length > 0;
  $("drift").hidden = !ready;
  $("driftNote").textContent = ready
    ? `Based on the last ${report.rows} applicants. PSI under 0.10 is stable. Over 0.25 means the inputs have shifted.`
    : `Needs at least ${report.needed} applicants. There are ${report.rows} so far.`;
  $("drift").tBodies[0].textContent = "";
  for (const f of report.features) {
    addRow($("drift"), [[f.name.replaceAll("_", " ")], [f.psi.toFixed(3)], [f.status, f.status]]);
  }
}

async function loadMore() {
  const page = await get(`/decisions?limit=25${nextId ? `&before_id=${nextId}` : ""}`);
  for (const d of page.items) {
    addRow($("decisions"), [
      [d.id], [new Date(d.created_at).toLocaleString()], [money(d.applicant.loan_amount)],
      [money(d.applicant.monthly_income)], [d.applicant.sub_grade], [percent(d.prob_default)],
      [d.decision, d.decision], [d.model_version],
    ]);
  }
  nextId = page.next_before_id;
  $("more").hidden = nextId === null;
}

$("login").addEventListener("submit", async (event) => {
  event.preventDefault();
  key = $("key").value;
  nextId = null;
  $("message").textContent = "Loading…";
  try {
    const [summary, drift] = await Promise.all([get("/decisions/summary"), get("/monitoring/drift")]);
    $("decisions").tBodies[0].textContent = "";
    showCards(summary);
    showDrift(drift);
    await loadMore();
    $("content").hidden = false;
    $("login").hidden = true;
  } catch (error) {
    $("message").textContent = error.message;
  }
});

$("more").addEventListener("click", () => loadMore().catch((e) => alert(e.message)));
