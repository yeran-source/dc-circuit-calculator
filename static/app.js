const tbody = document.querySelector("#elementTable tbody");
const errorBox = document.querySelector("#errorBox");
const results = document.querySelector("#results");
const schematic = document.querySelector("#schematic");
const exampleBar = document.querySelector("#exampleBar");
const exampleNotes = document.querySelector("#exampleNotes");

let examples = [];
let currentLayoutHint = null;

function kindLabel(kind) {
  return { R: "电阻 R", V: "电压源 V", I: "电流源 I" }[kind] || kind;
}

function unitOf(kind) {
  return { R: "Ω", V: "V", I: "A" }[kind] || "";
}

function addRow(data = { name: "", kind: "R", n1: "", n2: "0", value: "" }) {
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td><input class="name" value="${data.name ?? ""}" placeholder="R1" /></td>
    <td>
      <select class="kind">
        <option value="R">电阻 R</option>
        <option value="V">电压源 V</option>
        <option value="I">电流源 I</option>
      </select>
    </td>
    <td><input class="n1" value="${data.n1 ?? ""}" placeholder="1" /></td>
    <td><input class="n2" value="${data.n2 ?? "0"}" placeholder="0" /></td>
    <td><input class="value" type="number" step="any" value="${data.value ?? ""}" placeholder="数值" /></td>
    <td><button type="button" class="ghost del">删除</button></td>
  `;
  tr.querySelector(".kind").value = data.kind || "R";
  tr.querySelector(".del").addEventListener("click", () => {
    tr.remove();
    previewFromTable();
  });
  tr.querySelectorAll("input, select").forEach((el) => {
    el.addEventListener("input", previewFromTable);
    el.addEventListener("change", previewFromTable);
  });
  tbody.appendChild(tr);
}

function previewFromTable() {
  exampleNotes.classList.add("hidden");
  const elements = readElements().filter((item) => item.name && item.n1 && item.n2 && item.value);
  if (!elements.length) return;
  const nodeNames = new Set(["0"]);
  elements.forEach((el) => {
    nodeNames.add(el.n1);
    nodeNames.add(el.n2);
  });
  const nodes = {};
  const live = [...nodeNames].filter((n) => n !== "0").sort(nodeSort);
  live.forEach((name, i) => {
    const hinted = currentLayoutHint && currentLayoutHint.nodes && currentLayoutHint.nodes[name];
    nodes[name] = hinted ? hinted : [90 + i * 150, 80];
  });
  nodes["0"] = [260, 280];
  renderSchematic({ nodes, ground: "0", elements });
}

function readElements() {
  return [...tbody.querySelectorAll("tr")].map((tr) => ({
    name: tr.querySelector(".name").value.trim(),
    kind: tr.querySelector(".kind").value,
    n1: tr.querySelector(".n1").value.trim(),
    n2: tr.querySelector(".n2").value.trim(),
    value: Number(tr.querySelector(".value").value),
  })).filter((item) => item.name || item.n1 || item.n2 || item.value);
}

function setElements(elements) {
  tbody.innerHTML = "";
  elements.forEach(addRow);
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.classList.add("hidden");
  errorBox.textContent = "";
}

function formatNumber(value) {
  if (Math.abs(value) < 1e-12) return "0";
  return Number(value.toFixed(6)).toString();
}

function renderSchematic(layout) {
  if (!layout || !layout.elements || !layout.elements.length) {
    schematic.className = "schematic empty";
    schematic.textContent = "尚未输入电路";
    return;
  }
  const nodes = layout.nodes;
  const ground = layout.ground || "0";
  const liveNodes = Object.entries(nodes).filter(([name]) => name !== ground);
  const xs = liveNodes.map(([, p]) => p[0]);
  const ys = liveNodes.map(([, p]) => p[1]);
  const railY = Math.max(...ys) + 150;
  const minX = Math.min(...xs) - 80;
  const maxX = Math.max(...xs) + 80;
  const minY = Math.min(...ys) - 50;
  const width = Math.max(480, maxX - minX);
  const height = Math.max(340, railY + 50 - minY);

  const pairCount = {};
  const drawn = layout.elements.map((el) => {
    const key = [el.n1, el.n2].sort().join("-");
    pairCount[key] = (pairCount[key] || 0) + 1;
    return { ...el, pairKey: key, pairIndex: pairCount[key] - 1, pairTotal: 0 };
  });
  drawn.forEach((el) => {
    el.pairTotal = pairCount[el.pairKey];
  });

  const parts = [];
  parts.push(`<svg viewBox="${minX} ${minY} ${width} ${height}" xmlns="http://www.w3.org/2000/svg">`);
  parts.push(`<line x1="${minX + 20}" y1="${railY}" x2="${maxX - 20}" y2="${railY}" stroke="#1f2a33" stroke-width="2.4"/>`);
  const gx = (minX + maxX) / 2;
  parts.push(`<path d="M${gx - 14} ${railY + 10} H${gx + 14} M${gx - 9} ${railY + 16} H${gx + 9} M${gx - 4} ${railY + 22} H${gx + 4}" stroke="#1f2a33" stroke-width="2" fill="none"/>`);
  parts.push(`<text x="${gx + 20}" y="${railY + 18}" font-size="14" fill="#1f2a33">节点 0（地）</text>`);

  drawn.forEach((el) => {
    parts.push(drawElement(el, nodes, ground, railY));
  });
  liveNodes.forEach(([name, pos]) => {
    const [x, y] = pos;
    parts.push(`<circle cx="${x}" cy="${y}" r="7" fill="#0f5c6b" />`);
    parts.push(`<text x="${x + 10}" y="${y - 12}" font-size="14" fill="#1f2a33">节点 ${name}</text>`);
  });
  parts.push("</svg>");
  schematic.className = "schematic";
  schematic.innerHTML = parts.join("");
}

function endpoint(el, nodeName, nodes, ground, railY) {
  if (nodeName !== ground) return nodes[nodeName];
  const other = el.n1 === ground ? el.n2 : el.n1;
  const [x] = nodes[other] || [200, 80];
  return [x, railY];
}

function drawElement(el, nodes, ground, railY) {
  const [bx1, by1] = endpoint(el, el.n1, nodes, ground, railY);
  const [bx2, by2] = endpoint(el, el.n2, nodes, ground, railY);
  let x1 = bx1;
  let y1 = by1;
  let x2 = bx2;
  let y2 = by2;
  let dx = x2 - x1;
  let dy = y2 - y1;
  let len = Math.hypot(dx, dy) || 1;
  let ux = dx / len;
  let uy = dy / len;
  let px = -uy;
  let py = ux;
  const shift = (el.pairIndex - (el.pairTotal - 1) / 2) * 58;
  x1 += px * shift;
  y1 += py * shift;
  x2 += px * shift;
  y2 += py * shift;
  const stubs = Math.abs(shift) < 1e-6 ? "" : `
    <line x1="${bx1}" y1="${by1}" x2="${x1}" y2="${y1}" stroke="#8aa0a8" stroke-width="2"/>
    <line x1="${bx2}" y1="${by2}" x2="${x2}" y2="${y2}" stroke="#8aa0a8" stroke-width="2"/>
  `;
  const baseMx = (bx1 + bx2) / 2;
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  dx = x2 - x1;
  dy = y2 - y1;
  len = Math.hypot(dx, dy) || 1;
  ux = dx / len;
  uy = dy / len;
  px = -uy;
  py = ux;
  const color = el.kind === "R" ? "#c45c26" : el.kind === "V" ? "#0f5c6b" : "#1f7a4d";
  const label = `${el.name}  ${el.value}${unitOf(el.kind)}`;
  let symbol = "";
  if (el.kind === "R") {
    const pts = [];
    for (let i = 0; i <= 6; i++) {
      const t = (i / 6 - 0.5) * 36;
      const side = i === 0 || i === 6 ? 0 : (i % 2 === 0 ? 8 : -8);
      pts.push(`${mx + ux * t + px * side},${my + uy * t + py * side}`);
    }
    symbol = `<polyline points="${pts.join(" ")}" fill="none" stroke="${color}" stroke-width="2.4"/>`;
  } else if (el.kind === "V") {
    const plusX = x1 - ux * 22;
    const plusY = y1 - uy * 22;
    symbol = `
      <circle cx="${mx}" cy="${my}" r="16" fill="#fff" stroke="${color}" stroke-width="2.4"/>
      <text x="${plusX - 4}" y="${plusY + 4}" font-size="13" fill="${color}">+</text>
    `;
  } else {
    symbol = `
      <circle cx="${mx}" cy="${my}" r="16" fill="#fff" stroke="${color}" stroke-width="2.4"/>
      <path d="M${mx - ux * 8} ${my - uy * 8} L${mx + ux * 8} ${my + uy * 8}" stroke="${color}" stroke-width="2.4"/>
      <path d="M${mx + ux * 8} ${my + uy * 8} L${mx + ux * 2 - px * 5} ${my + uy * 2 - py * 5} M${mx + ux * 8} ${my + uy * 8} L${mx + ux * 2 + px * 5} ${my + uy * 2 + py * 5}" stroke="${color}" stroke-width="2.4"/>
    `;
  }
  const labelPos = placeLabel(el, mx, my, ux, uy, baseMx);
  return `
    ${stubs}
    <line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#8aa0a8" stroke-width="2"/>
    ${symbol}
    <text x="${labelPos.x}" y="${labelPos.y}" font-size="13" fill="${color}" text-anchor="${labelPos.anchor}">${label}</text>
  `;
}

function placeLabel(el, mx, my, ux, uy, baseMx) {
  const vertical = Math.abs(uy) >= Math.abs(ux);
  if (vertical) {
    const putLeft = el.pairTotal > 1 ? mx <= baseMx : mx < 250;
    return {
      x: mx + (putLeft ? -20 : 20),
      y: my + 4,
      anchor: putLeft ? "end" : "start",
    };
  }
  const putAbove = el.pairTotal > 1 ? el.pairIndex === 0 : true;
  return {
    x: mx,
    y: my + (putAbove ? -22 : 28),
    anchor: "middle",
  };
}

function renderMethod(block) {
  const voltageRows = Object.keys(block.voltages).sort(nodeSort).map((n) =>
    `<tr><td>V${n}</td><td>${formatNumber(block.voltages[n])} V</td></tr>`
  ).join("");
  const currentRows = Object.keys(block.currents).map((name) =>
    `<tr><td>I(${name})</td><td>${formatNumber(block.currents[name])} A</td></tr>`
  ).join("");
  const steps = block.steps.map((step) => `
    <div class="step">
      <h4>${step.title}</h4>
      <pre>${step.lines.map(escapeHtml).join("\n")}</pre>
    </div>
  `).join("");
  const kcl = (block.kcl_check || []).map((row) =>
    `<div class="${row.ok ? "ok" : "error"}">${escapeHtml(row.text)}</div>`
  ).join("");
  return `
    <article class="method-block">
      <h3>${block.method_name}</h3>
      ${steps}
      <div class="grid-2">
        <div>
          <h4>节点电压汇总</h4>
          <table><thead><tr><th>节点电压</th><th>数值</th></tr></thead><tbody>${voltageRows}</tbody></table>
        </div>
        <div>
          <h4>支路电流汇总</h4>
          <table><thead><tr><th>支路电流</th><th>数值</th></tr></thead><tbody>${currentRows}</tbody></table>
        </div>
      </div>
      <div class="step"><h4>KCL 复查</h4>${kcl}</div>
    </article>
  `;
}

function nodeSort(a, b) {
  const na = Number(a), nb = Number(b);
  if (!Number.isNaN(na) && !Number.isNaN(nb)) return na - nb;
  return String(a).localeCompare(String(b), "zh");
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

async function solve(method) {
  clearError();
  const elements = readElements();
  try {
    const response = await fetch("/api/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ elements, method, layout: currentLayoutHint }),
    });
    const data = await response.json();
    if (!data.ok) {
      showError(data.error || "求解失败");
      return;
    }
    renderSchematic(data.layout);
    const chunks = [];
    if (data.nodal) chunks.push(renderMethod(data.nodal));
    if (data.mesh) chunks.push(renderMethod(data.mesh));
    results.className = "results-body";
    results.innerHTML = chunks.join("");
    document.querySelector("#resultsCard").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    showError("无法连接本地服务，请确认已经运行 start.bat 或 python app.py。");
  }
}

function loadExample(example) {
  currentLayoutHint = example.layout || null;
  setElements(example.elements);
  exampleNotes.classList.remove("hidden");
  exampleNotes.innerHTML = `<strong>${example.title}</strong><br>${example.summary}<br>手算要点：${example.hand_notes.join(" ")}`;
  renderSchematic({
    nodes: example.layout.nodes,
    ground: "0",
    elements: example.elements.map((el) => {
      const p1 = example.layout.nodes[el.n1];
      const p2 = example.layout.nodes[el.n2];
      return { ...el, x1: p1[0], y1: p1[1], x2: p2[0], y2: p2[1] };
    }),
  });
  results.className = "results-body empty";
  results.textContent = "已载入例题，请选择分析方法。";
}

async function init() {
  document.querySelector("#addRowBtn").addEventListener("click", () => addRow());
  document.querySelector("#clearBtn").addEventListener("click", () => {
    currentLayoutHint = null;
    setElements([]);
    addRow();
    schematic.className = "schematic empty";
    schematic.textContent = "尚未输入电路";
    exampleNotes.classList.add("hidden");
    results.className = "results-body empty";
    results.textContent = "尚未计算";
    clearError();
  });
  document.querySelector("#solveNodalBtn").addEventListener("click", () => solve("nodal"));
  document.querySelector("#solveMeshBtn").addEventListener("click", () => solve("mesh"));
  document.querySelector("#solveBothBtn").addEventListener("click", () => solve("both"));

  const response = await fetch("/api/examples");
  const data = await response.json();
  examples = data.examples || [];
  exampleBar.innerHTML = "";
  examples.forEach((example) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = example.title;
    btn.addEventListener("click", () => loadExample(example));
    exampleBar.appendChild(btn);
  });

  const params = new URLSearchParams(location.search);
  const exampleId = params.get("example");
  const method = params.get("method");
  const selected = examples.find((item) => item.id === exampleId) || examples[0];
  if (selected) loadExample(selected);
  else addRow();
  if (method) await solve(method);
}

init();
