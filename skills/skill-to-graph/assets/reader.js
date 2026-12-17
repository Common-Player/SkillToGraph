let mode,
  view,
  index,
  children,
  opened,
  current,
  model,
  plan,
  scenario,
  step = 0;
const stage = $("#stage"),
  scene = $("#scene"),
  modal = $("#dialog"),
  menu = $("#menu"),
  search = $("#search");
let scale = 1,
  dx = 0,
  dy = 0;
const phone = matchMedia("(max-width: 820px)");
function setView(key, first) {
  mode = key;
  view = graph.views[key];
  index = new Map(view.nodes.map((n) => [n.id, n]));
  children = new Map();
  for (const n of view.nodes) {
    if (!children.has(n.parent)) children.set(n.parent, []);
    children.get(n.parent).push(n);
  }
  opened = new Set();
  scenario = null;
  current =
    first ||
    children.get(undefined).find((n) => n.kind === "decision")?.id ||
    view.nodes.find((n) => !n.parent).id;
  search.value = "";
  staticUI();
  rebuild();
}
function staticUI() {
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  $("#tabs").innerHTML = ["overview", "workflow", "architecture"]
    .map(
      (k) =>
        `<button data-action="tab" data-key="${k}" aria-pressed="${mode === k}">${glyph(k, 17)}${t(k)}</button>`,
    )
    .join("");
  $("#lang").innerHTML = glyph("lang") + `<span>${lang === "zh" ? "EN" : "中文"}</span>`;
  $("#export").innerHTML = glyph("export", 16) + `<span>${t("export")}</span>` + glyph("down", 14);
  $("#project").innerHTML =
    `<button data-action="about" title="${esc(graph.name)}">${glyph("cube", 19)}<strong>${esc(graph.name)}</strong></button>
 <p>${esc(graph.description)}</p>`;
  $("#glass").innerHTML = glyph("search", 17);
  search.placeholder = t("search");
  search.setAttribute("aria-label", t("search"));
  for (const el of document.querySelectorAll("[data-icon]")) {
    el.innerHTML = glyph(el.dataset.icon, 17);
    tip(el, t(el.dataset.action));
  }
  $("#files").innerHTML =
    glyph("folder", 17) + t("files") + `<small>${Object.keys(graph.lines).length}</small>`;
  $("#about").innerHTML =
    glyph("info", 17) +
    t("about") +
    (graph.meta.warnings.length ? ' <i class="warning"></i>' : "") +
    `<small>${t(graph.curated.includes(mode) ? "curated" : "auto")}</small>`;
  for (const key of ["export", "lang", "focus"]) tip($("#" + key), t(key));
  tip($("#zoom"), t("actual"));
  stage.setAttribute("aria-label", t(mode));
  $("#legend").innerHTML = button("legend", "group", `<span>${t("legend")}</span>`);
  refreshPanels();
}
function refreshPanels() {
  const focused = document.body.classList.contains("hideL") && document.body.classList.contains("hideR");
  $("#focus").innerHTML = glyph(focused ? "minimize" : "maximize", 17);
}
function rebuild() {
  model = project(view, children, opened);
  plan = layout(model, mode === "workflow", children);
  scene.innerHTML = draw(model, plan);
  $("#legend").classList.toggle("notice", !!(plan.compact || model.limited));
  $("#layout-note").textContent = plan.compact ? t("dense") : model.limited ? t("limited") : "";
  $("#layout-note").hidden = !(plan.compact || model.limited);
  fit(false);
  refresh();
}
function refresh(scroll = false) {
  outline();
  pathbar();
  paint();
  inspector();
  if (scroll) $("#outline .active")?.scrollIntoView({ block: "nearest" });
}
function outline() {
  const q = search.value.trim().toLowerCase();
  const count = model.nodes.length;
  $("#list-title").innerHTML =
    `${t("nodes")} <small>${count}</small>` + (opened.size ? button("collapse", "collapse") : "");
  function row(n, depth) {
    const kids = children.get(n.id),
      expanded = opened.has(n.id);
    const title = kids ? (expanded ? t("collapse") : t("expand")) : n.label;
    const tail = kids ? button("toggle", expanded ? "down" : "right", "", n.id, title) : "";
    return (
      `<div class="row ${n.id === current ? "active" : ""}" style="padding-left:${Math.min(depth, 3) * 14 + 9}px">
     <button data-action="node" data-key="${n.id}" title="${esc(n.label)}">${badge(n.kind)}<span>${esc(n.label)}</span></button>${tail}</div>` +
      (!q && expanded ? kids.map((k) => row(k, depth + 1)).join("") : "")
    );
  }
  const matches = q
    ? view.nodes.filter((n) =>
        [n.label, n.description, n.source.file, t(n.kind)].join(" ").toLowerCase().includes(q),
      )
    : children.get(undefined);
  if (q) $("#list-title").innerHTML = `${t("nodes")} <small>${matches.length}</small>`;
  $("#outline").innerHTML = matches.map((n) => row(n, 0)).join("") || `<p>${t("empty")}</p>`;
}
function paint(hover) {
  let active = hover || current;
  const route = scenario?.path,
    related = new Set([active]);
  scene.querySelectorAll(".edge").forEach((el) => {
    const { a, b } = el.dataset;
    const hot = route
      ? route.some((v, i) => v === a && route[i + 1] === b)
      : a === active || b === active;
    if (hot) {
      related.add(a);
      related.add(b);
    }
    el.classList.toggle("hot", hot);
    el.classList.toggle("dim", !!route && !hot);
  });
  scene.querySelectorAll(".card").forEach((el) => {
    const id = el.dataset.id;
    el.classList.toggle("selected", id === current);
    el.classList.toggle("traced", !!route && route.includes(id));
    el.classList.toggle("dim", route ? !route.includes(id) : !!hover && !related.has(id));
    el.setAttribute("aria-pressed", String(id === current));
  });
}
function reveal(id) {
  if (!index.has(id)) return;
  let changed = false;
  for (let p = index.get(id).parent; p; p = index.get(p).parent) {
    if (!opened.has(p)) {
      opened.add(p);
      changed = true;
    }
  }
  if (opened.has(id)) {
    fold(id);
    changed = true;
  }
  if (scenario) {
    const pos = scenario.path.indexOf(id);
    if (pos < 0) scenario = null;
    else step = pos;
  }
  current = id;
  if (changed) {
    rebuild();
    $("#outline .active")?.scrollIntoView({ block: "nearest" });
  } else refresh(true);
  if (!plan.nodes.has(id)) return;
  ensure(id);
}
function choose(id) {
  reveal(id);
  if (phone.matches) document.body.classList.remove("mobileL");
  document.body.classList.remove("hideR");
  refreshPanels();
}
function fold(id) {
  opened.delete(id);
  for (const child of children.get(id) || []) fold(child.id);
}
function toggle(id) {
  if (!children.has(id)) return;
  scenario = null;
  if (opened.has(id)) {
    fold(id);
    current = id;
  } else {
    for (let k = id; k; k = index.get(k).parent) opened.add(k);
    current = children.get(id)[0].id;
  }
  search.value = "";
  rebuild();
  ensure(current);
}
function pathbar() {
  const box = $("#pathbar");
  if (!view.scenarios.length && !opened.size) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.innerHTML =
    (opened.size ? button("collapse", "collapse", t("collapse")) : "") +
    (opened.size && view.scenarios.length ? '<span class="divider"></span>' : "") +
    (view.scenarios.length
      ? button("path", "path", `<span>${esc(scenario?.label || t("path"))}</span>` + glyph("down", 13))
      : "");
  if (scenario) {
    box.innerHTML +=
      '<span class="divider"></span>' +
      button("back", "left") +
      `<small>${step + 1}/${scenario.path.length}</small>` +
      button("forward", "right") +
      button("clear", "close", "", "", t("close"));
    box.querySelector('[data-action="back"]').disabled = step === 0;
    box.querySelector('[data-action="forward"]').disabled = step === scenario.path.length - 1;
  }
}
function startPath(i) {
  scenario = view.scenarios[i];
  step = 0;
  current = scenario.path[0];
  search.value = "";
  opened.clear();
  rebuild();
  ensure(current);
  $("#outline").scrollTop = 0;
}
function linesOf(file) {
  const text = files[file] || "";
  return text.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/);
}
function range(node) {
  return "L" + node.source.start + (node.source.start !== node.source.end ? "–" + node.source.end : "");
}
function inspector() {
  const n = index.get(current),
    src = n.source;
  const kids = children.get(current);
  const outs = model.edges.filter((e) => e.from === current);
  const ins = model.edges.filter((e) => e.to === current && e.from !== current);
  const isFlow = outs.length && outs.every((e) => e.kind === "flow" || e.kind === "inferred");
  const rel = outs.length ? outs : ins;
  const details = rel
    .map((e) => {
      const id = e.from === current ? e.to : e.from;
      const label = e.label || (e.kind === "inferred" ? t("inferred") : "");
      return `<button class="connection" data-action="node" data-key="${id}" title="${esc(label + " " + index.get(id).label)}">
    ${label ? `<em>${esc(label)}</em>` : badge(index.get(id).kind)}
    ${outs.length ? "" : glyph("left", 14)}<span>${esc(index.get(id).label)}</span>${outs.length ? glyph("arrow", 15) : ""}</button>`;
    })
    .join("");
  const has = Object.hasOwn(files, src.file);
  const snippet = has
    ? linesOf(src.file)
        .slice(src.start - 1, Math.min(src.end, src.start + 8))
        .map(
          (s, i) =>
            `<div class="line"><b>${src.start + i}</b><code>${esc(s.slice(0, 300)) || " "}</code></div>`,
        )
        .join("")
    : "";
  $("#right").innerHTML = `
 <div class="section">${t("select")}${button("right", "close", "", "", t("close"))}</div>
 <div class="kind" style="color:${themes[n.kind][0]}">${badge(n.kind, true)}${t(n.kind)}</div>
 <h2>${esc(n.label)}</h2>
 <p class="description">${esc(n.description)}</p>
 ${kids ? button("toggle", "group", t("expand") + " · " + kids.length, n.id) : ""}
 ${n.parent ? button("toggle", "collapse", esc(index.get(n.parent).label), n.parent, t("collapse")) : ""}
 <div class="section source-heading">${t("source")} ${has ? button("source", "maximize", "", "", t("viewAll")) : ""}</div>
 <div class="snippet"><button data-action="source" title="${esc(src.file)}">${glyph("file", 15)}<span>${esc(src.file)}</span><small>${range(n)}</small></button>
 ${has ? `<div class="excerpt" data-action="source">${snippet}</div>` : `${sourceLink(src.file, src)}`}</div>
 ${has ? button("source", "source", t("viewAll")) : ""}
 ${rel.length ? `<div class="section">${t(isFlow ? "next" : "related")} <small>${rel.length}</small></div>${details}` : ""}`;
  $("#right").scrollTop = 0;
}
function message(title, body, wide = false) {
  modal.className = wide ? "wide" : "";
  modal.innerHTML = `<div class="heading"><h2>${esc(title)}</h2>${button("close", "close")}</div>${body}`;
  if (!modal.open) modal.showModal();
}
function showFiles(file, highlight) {
  const keys = Object.keys(graph.lines);
  const name = file || index.get(current).source.file;
  const valid = Object.hasOwn(files, name);
  const github = sourceUrl(name, highlight);
  message(
    t("files"),
    `<div id="browser"><div class="file-list">
 <input id="find-file" type="search" placeholder="${t("searchFile")}" aria-label="${t("searchFile")}">
 <div>${keys.map((f) => `<button data-action="file" data-key="${esc(f)}" class="${f === name ? "active" : ""}">${glyph("file", 15)}${esc(f)}</button>`).join("")}</div></div>
 <div class="file-content"><div class="filename">${esc(name)}${github ? `<a href="${esc(github)}" title="${t("github")}" target="_blank" rel="noreferrer">${glyph("open", 16)}</a>` : ""}</div>
 <div class="code"></div><small>${t(valid ? "sourceHelp" : "hide")}</small></div></div>`,
    true,
  );
  const code = modal.querySelector(".code");
  const choices = modal.querySelectorAll(".file-list button");
  modal.querySelector("#find-file").oninput = (e) =>
    choices.forEach(
      (b) => (b.hidden = !b.dataset.key.toLowerCase().includes(e.target.value.toLowerCase())),
    );
  modal.querySelector(".file-list .active")?.scrollIntoView({ block: "nearest" });
  if (!valid) {
    code.innerHTML = sourceLink(name, highlight);
    return;
  }
  const lines = linesOf(name),
    limit = graph.lines[name];
  const matches = [mode, ...Object.keys(graph.views).filter((v) => v !== mode)].flatMap((v) =>
    graph.views[v].nodes
      .filter((n) => n.source.file === name)
      .sort((a, b) => a.source.end - a.source.start - (b.source.end - b.source.start))
      .map((n) => ({ n, v })),
  );
  // Render chunks for unusually long source files.
  const pos = Math.max(1, (highlight?.start || 1) - 120);
  function show(start) {
    const end = Math.min(limit, start + 599);
    let rows = "";
    for (let i = start; i <= end; i++) {
      const m = matches.find(({ n }) => n.source.start <= i && n.source.end >= i);
      const hl = highlight && highlight.start <= i && highlight.end >= i;
      const number = m
        ? `<button data-action="jump" data-key="${m.n.id}" data-mode="${m.v}" title="${esc(t("jump") + " · " + m.n.label)}">${i}</button>`
        : `<b>${i}</b>`;
      rows += `<div class="line ${hl ? "marked" : ""}">${number}<code>${esc(lines[i - 1] || " ")}</code></div>`;
    }
    code.innerHTML =
      (start > 1 ? '<button id="earlier">↑ ' + t("more") + "</button>" : "") +
      rows +
      (end < limit ? '<button id="later">↓ ' + t("more") + "</button>" : "");
    if ($("#earlier")) $("#earlier").onclick = () => show(Math.max(1, start - 600));
    if ($("#later")) $("#later").onclick = () => show(end + 1);
    const marked = code.querySelector(".marked");
    code.scrollTop = marked ? Math.max(0, marked.offsetTop - 80) : 0;
  }
  show(pos);
}
function pop(el, html) {
  menu.innerHTML = html;
  menu.hidden = false;
  const r = el.getBoundingClientRect();
  menu.style.left = Math.max(8, Math.min(innerWidth - menu.offsetWidth - 8, r.left)) + "px";
  menu.style.top =
    (r.bottom + menu.offsetHeight + 10 <= innerHeight
      ? r.bottom + 6
      : Math.max(8, r.top - menu.offsetHeight - 6)) + "px";
  menu.querySelector("button")?.focus({ preventScroll: true });
}
function download(key) {
  const [text, type, ext] =
    key === "svg"
      ? [svgFile(scene, plan), "image/svg+xml", "svg"]
      : key === "mermaid"
        ? [mermaid(model, mode === "workflow"), "text/plain", "mmd"]
        : [JSON.stringify(graph, null, 2), "application/json", "json"];
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: type + ";charset=utf-8" }));
  a.download = graph.name.replace(/[^\p{L}\p{N}_.-]+/gu, "-") + "-" + mode + "." + ext;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
function legend() {
  const kinds = new Set(view.nodes.map((n) => n.kind));
  message(
    t("legend"),
    `<div class="kinds">${[...kinds].map((k) => `<span>${badge(k)}${t(k)}</span>`).join("")}</div>
 ${[...new Set(view.edges.map((e) => e.kind))].map((k) => `<p><i class="sample ${k}"></i>${t(k)}</p>`).join("")}
 <p>${t("explain")}</p>`,
  );
}
function about() {
  message(
    graph.name,
    `<p>${esc(graph.description)}</p><p>${t("origin")} · ${esc(graph.meta.origin)}</p>
 ${Object.entries(graph.views)
   .map(
     ([
       v,
       o,
     ]) => `<div class="stat"><strong>${t(v)}</strong><span>${o.nodes.length} ${t("nodes")} · ${o.edges.length} ${t("edges")}</span>
 <small>${t(graph.curated.includes(v) ? "curated" : "auto")}</small></div>`,
   )
   .join("")}
 <p>${t("explain")}</p><p>${t(Object.keys(files).length ? "privacy" : "private")}</p>
 ${graph.meta.warnings.map((m) => `<p class="warning-text">${esc(m)}</p>`).join("")}`,
  );
}
function help() {
  message(
    t("help"),
    `<p>${t("click")} ${t("move")}</p>
 ${[
   ["/", "search"],
   ["F", "fit"],
   ["+", "plus"],
   ["−", "minus"],
   ["0", "actual"],
   ["[", "left"],
   ["]", "right"],
   ["← →", "path"],
   ["Esc", "close"],
 ]
   .map(([k, a]) => `<div class="shortcut">${t(a)}<kbd>${k}</kbd></div>`)
   .join("")}`,
  );
}
function panels(side) {
  const body = document.body.classList;
  if (phone.matches) {
    if (side === "L") {
      body.toggle("mobileL");
      body.add("hideR");
    } else if (side === "R") {
      body.toggle("hideR");
      body.remove("mobileL");
    } else {
      body.remove("mobileL");
      body.add("hideR");
      fit(true);
    }
  } else if (side) {
    body.toggle("hide" + side);
  } else {
    const full = body.contains("hideL") && body.contains("hideR");
    body.toggle("hideL", !full);
    body.toggle("hideR", !full);
  }
  refreshPanels();
}
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-action]"),
    id = el?.dataset.key;
  const name = el?.dataset.action;
  if (e.target === modal) {
    modal.close();
    return;
  }
  if (!menu.hidden) {
    menu.hidden = true;
    if (menu.dataset.source === name) return;
  }
  menu.dataset.source = name || "";
  switch (name) {
    case "tab":
      setView(id);
      break;
    case "node":
      choose(id);
      break;
    case "toggle":
      toggle(id);
      break;
    case "collapse":
      while (index.get(current).parent) current = index.get(current).parent;
      opened.clear();
      rebuild();
      ensure(current);
      break;
    case "lang":
      lang = lang === "en" ? "zh" : "en";
      staticUI();
      rebuild();
      break;
    case "close":
      modal.close();
      break;
    case "left":
      panels("L");
      break;
    case "right":
      panels("R");
      break;
    case "focus":
      panels();
      break;
    case "fit":
      fit(true);
      break;
    case "actual":
      zoom(1);
      break;
    case "minus":
      zoom(scale / 1.2);
      break;
    case "plus":
      zoom(scale * 1.2);
      break;
    case "help":
      help();
      break;
    case "about":
      about();
      break;
    case "legend":
      legend();
      break;
    case "source":
      showFiles(index.get(current).source.file, index.get(current).source);
      break;
    case "files":
      showFiles();
      break;
    case "file":
      showFiles(id);
      break;
    case "jump":
      modal.close();
      if (mode !== el.dataset.mode) setView(el.dataset.mode);
      choose(id);
      break;
    case "export":
      pop(
        el,
        button("save", "svg", t("svg"), "svg", t("svg")) +
          button("save", "workflow", t("mermaid"), "mermaid", t("mermaid")) +
          button("save", "json", t("graphjson"), "json", t("graphjson")),
      );
      break;
    case "save":
      download(id);
      break;
    case "path":
      pop(
        el,
        view.scenarios.map((s, i) => button("scenario", "path", esc(s.label), i, s.label)).join("") +
          `<small>${t("pathsNote")}</small>`,
      );
      break;
    case "scenario":
      startPath(+id);
      break;
    case "back":
      advance(-1);
      break;
    case "forward":
      advance(1);
      break;
    case "clear":
      scenario = null;
      refresh();
      break;
  }
});
function advance(diff) {
  const next = step + diff;
  if (!scenario || next < 0 || next >= scenario.path.length) return;
  step = next;
  current = scenario.path[step];
  refresh(true);
  ensure(current);
}
search.addEventListener("input", outline);
search.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    const target = $("#outline [data-action=node]");
    if (target) {
      search.blur();
      choose(target.dataset.key);
    }
  } else if (e.key === "Escape") {
    search.value = "";
    outline();
    search.blur();
    e.preventDefault();
  }
});
document.addEventListener("keydown", (e) => {
  if (modal.open || e.target.tagName === "INPUT" || e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "Escape") {
    if (!menu.hidden) menu.hidden = true;
    else if (scenario) {
      scenario = null;
      refresh();
    } else if (phone.matches) panels();
    else if (document.body.matches(".hideL.hideR")) panels();
    return;
  }
  if (["Enter", " "].includes(e.key) && e.target.closest(".card")) {
    e.preventDefault();
    const id = e.target.closest(".card").dataset.id;
    if (e.shiftKey) toggle(id);
    else choose(id);
    return;
  }
  if (e.key === "/") {
    e.preventDefault();
    document.body.classList.remove("hideL");
    if (phone.matches) {
      document.body.classList.add("mobileL");
      document.body.classList.add("hideR");
    }
    search.focus();
    search.select();
    refreshPanels();
    return;
  }
  const keys = {
    "[": () => panels("L"),
    "]": () => panels("R"),
    f: () => fit(true),
    "+": () => zoom(scale * 1.2),
    "=": () => zoom(scale * 1.2),
    "-": () => zoom(scale / 1.2),
    0: () => zoom(1),
    ArrowLeft: () => advance(-1),
    ArrowRight: () => advance(1),
    "?": help,
  };
  if (Object.hasOwn(keys, e.key)) {
    e.preventDefault();
    keys[e.key]();
  }
});
function transform() {
  scene.setAttribute("transform", `translate(${dx} ${dy}) scale(${scale})`);
  $("#zoom").textContent = Math.round(scale * 100) + "%";
}
function fit(all) {
  if (!plan) return;
  const w = stage.clientWidth,
    h = stage.clientHeight;
  const ratio = Math.min(1.1, (w - 42) / plan.width, (h - 144) / plan.height);
  scale = Math.max(all ? 0.005 : phone.matches ? 0.38 : 0.46, ratio);
  dx = (w - plan.width * scale) / 2;
  dy = Math.max(72, (h - plan.height * scale) / 2);
  transform();
  if (!all && ratio < scale && plan.nodes.has(current)) ensure(current);
}
function zoom(value, x = stage.clientWidth / 2, y = stage.clientHeight / 2) {
  const newScale = Math.min(3, Math.max(0.005, value)),
    ratio = newScale / scale;
  dx = x - (x - dx) * ratio;
  dy = y - (y - dy) * ratio;
  scale = newScale;
  transform();
}
function ensure(id) {
  const box = plan.nodes.get(id);
  if (!box) return;
  const x = dx + box.x * scale,
    y = dy + box.y * scale,
    w = stage.clientWidth,
    h = stage.clientHeight;
  if (x - (box.width / 2) * scale < 15 || x + (box.width / 2) * scale > w - 15)
    dx = w / 2 - box.x * scale;
  if (y - (box.height / 2) * scale < 64 || y + (box.height / 2) * scale > h - 64)
    dy = h / 2 - box.y * scale;
  transform();
}
stage.addEventListener(
  "wheel",
  (e) => {
    e.preventDefault();
    const rect = stage.getBoundingClientRect();
    zoom(
      scale *
        Math.exp(-Math.sign(e.deltaY) * Math.min(0.28, Math.abs(e.deltaY) * (e.ctrlKey ? 0.01 : 0.002))),
      e.clientX - rect.left,
      e.clientY - rect.top,
    );
  },
  { passive: false },
);
const pointers = new Map();
let tap,
  distance = 0,
  hovered;
stage.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  const pt = { x: e.clientX, y: e.clientY };
  pointers.set(e.pointerId, pt);
  stage.setPointerCapture(e.pointerId);
  tap =
    pointers.size === 1
      ? { ...pt, id: e.target.closest(".card")?.dataset.id, expand: e.target.closest(".toggle") }
      : null;
  stage.classList.add("dragging");
});
stage.addEventListener("pointermove", (e) => {
  const p = pointers.get(e.pointerId);
  if (!p) {
    const id = e.target.closest(".card")?.dataset.id;
    if (id !== hovered) {
      hovered = id;
      paint(id);
    }
    return;
  }
  const x = e.clientX,
    y = e.clientY;
  if (tap && Math.hypot(x - tap.x, y - tap.y) > 4) tap = null;
  if (pointers.size === 1 && !tap) {
    dx += x - p.x;
    dy += y - p.y;
    transform();
  }
  p.x = x;
  p.y = y;
  if (pointers.size === 2) {
    const [a, b] = pointers.values(),
      d = Math.hypot(a.x - b.x, a.y - b.y);
    const rect = stage.getBoundingClientRect();
    if (distance > 0)
      zoom((scale * d) / distance, (a.x + b.x) / 2 - rect.left, (a.y + b.y) / 2 - rect.top);
    distance = d;
  }
});
stage.addEventListener("pointerleave", () => {
  hovered = null;
  paint();
});
let lastTap = null;
function pointerEnd(e) {
  pointers.delete(e.pointerId);
  distance = 0;
  if (!pointers.size) stage.classList.remove("dragging");
  if (e.type === "pointerup" && tap?.id) {
    if (
      tap.expand ||
      (lastTap?.id === tap.id && performance.now() - lastTap.at < 350 && children.has(tap.id))
    ) {
      toggle(tap.id);
      lastTap = null;
    } else {
      choose(tap.id);
      lastTap = { id: tap.id, at: performance.now() };
    }
  } else if (tap && phone.matches) panels();
  tap = null;
}
stage.addEventListener("pointerup", pointerEnd);
stage.addEventListener("pointercancel", pointerEnd);
function responsive() {
  document.body.classList.remove("mobileL", "hideL");
  document.body.classList.toggle("hideR", phone.matches);
  refreshPanels();
}
phone.addEventListener("change", responsive);
const extraStyle = document.createElement("style");
extraStyle.textContent = svgStyle;
document.head.append(extraStyle);
responsive();
setView(content.view);
new ResizeObserver(() => fit(false)).observe(stage);

function sourceUrl(name, highlight) {
  if (!graph.meta.url) return "";
  const anchor = highlight ? "#L" + highlight.start + "-L" + highlight.end : "";
  return graph.meta.url + name.split("/").map(encodeURIComponent).join("/") + anchor;
}

function sourceLink(name, highlight) {
  const url = sourceUrl(name, highlight);
  if (!url) return `<p>${t("hide")}</p>`;
  return `<a class="permalink" href="${esc(url)}" target="_blank" rel="noreferrer">
    <span>${esc(graph.meta.origin.split("/").slice(0, 2).join("/"))}</span>
    ${t("github")} ${glyph("open", 14)}
  </a>`;
}
