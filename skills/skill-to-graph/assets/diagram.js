// Collapse a hierarchy onto the visible level. When a group is opened, links
// entering/leaving it attach to its internal roots/leaves respectively.
function project(view, children, opened) {
  const byId = new Map(view.nodes.map((n) => [n.id, n]));
  const shown = new Map(),
    gates = new Map(),
    visible = [];
  for (const node of view.nodes) {
    let id = node.id;
    for (let p = node.parent; p; p = byId.get(p).parent) if (!opened.has(p)) id = p;
    shown.set(node.id, id);
    if (id === node.id && !opened.has(id)) visible.push(node);
  }
  function boundary(id, enter) {
    const cacheKey = id + ":" + enter;
    if (gates.has(cacheKey)) return gates.get(cacheKey);
    if (!opened.has(id)) return [id];
    const kids = children.get(id),
      sibs = view.edges.filter((e) => byId.get(e.to).parent === id && byId.get(e.from).parent === id);
    const inner = new Set(sibs.map((e) => (enter ? e.to : e.from)));
    const ends = kids.filter((x) => !inner.has(x.id));
    const result = (ends.length ? ends : [enter ? kids[0] : kids.at(-1)]).flatMap((k) =>
      boundary(k.id, enter),
    );
    gates.set(cacheKey, result);
    return result;
  }
  const edges = [],
    seen = new Set();
  for (const e of view.edges) {
    const a = shown.get(e.from),
      b = shown.get(e.to);
    if (a === b && (e.from !== e.to || a !== e.from)) continue;
    for (const from of boundary(a, false)) {
      for (const to of boundary(b, true)) {
        const key = JSON.stringify([from, to, e.label, e.kind]);
        if (!seen.has(key)) {
          seen.add(key);
          edges.push({ ...e, from, to });
        }
        if (edges.length >= 4000) return { nodes: visible, edges, limited: true };
      }
    }
  }
  return { nodes: visible, edges };
}
const font = "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
const measure = document.createElement("canvas").getContext("2d");
function wrap(str, max, px = 15, lines = 2) {
  measure.font = `600 ${px}px ${font}`;
  const width = (s) => measure.measureText(s).width;
  let line = "",
    out = [];
  for (const char of [...str.replace(/\s+/g, " ")]) {
    if (width(line + char) > max) {
      if (out.length === lines - 1) {
        while (width(line + "…") > max) line = line.slice(0, -1);
        return [...out, line.trimEnd() + "…"];
      }
      const space = line.lastIndexOf(" ");
      if (space > line.length / 2 && /[A-Za-z]/.test(char)) {
        out.push(line.slice(0, space));
        line = line.slice(space + 1);
      } else {
        out.push(line);
        line = "";
      }
    }
    line += char;
  }
  return [...out, line.trim()];
}
function layout(model, vertical, children) {
  const ids = new Set(model.edges.flatMap((e) => [e.from, e.to]));
  const loose = model.nodes.filter((n) => !ids.has(n.id));
  const nodes = new Map(),
    edges = [];
  const g = new dagre.graphlib.Graph({ multigraph: true });
  g.setGraph({
    rankdir: vertical ? "TB" : "LR",
    ranksep: vertical ? 43 : 56,
    nodesep: vertical ? 58 : 26,
    ranker: model.nodes.length > 60 ? "longest-path" : "network-simplex",
  });
  const cardWidth = 246;
  for (const n of model.nodes) {
    const kids = children.get(n.id)?.length || 0;
    const lines = wrap(n.label, cardWidth - 76 - (kids ? 43 : 0));
    const box = { width: cardWidth, height: lines.length === 1 ? 68 : 84, lines, kids };
    nodes.set(n.id, box);
    if (ids.has(n.id)) g.setNode("v" + n.id, box);
  }
  // Dense or adversarial graphs still get a navigable grid rather than
  // unbounded layout work. Edge inspection remains available from each node.
  const compact = model.edges.length > 300 || ids.size > 155;
  let width = 0,
    height = 0;
  if (ids.size && !compact) {
    model.edges.forEach((e, i) => {
      const shortLabel = wrap(e.label, 125, 12, 1)[0];
      const w = shortLabel ? Math.ceil(measure.measureText(shortLabel).width) + 20 : 0;
      const edge = { width: w, height: w ? 22 : 0, labelpos: "c", shortLabel, data: e };
      g.setEdge("v" + e.from, "v" + e.to, edge, "e" + i);
      edges.push(edge);
    });
    dagre.layout(g);
    ({ width, height } = g.graph());
  }
  const grid = compact ? model.nodes : loose;
  if (grid.length) {
    const columns = Math.min(grid.length, Math.max(1, Math.ceil(Math.sqrt(grid.length / 2))));
    const gridWidth = columns * (cardWidth + 26) - 26;
    const offset = Math.max(0, (gridWidth - width) / 2);
    if (offset && !compact) {
      for (const id of ids) nodes.get(id).x += offset;
      for (const e of edges) {
        e.points.forEach((p) => (p.x += offset));
        e.x += offset;
      }
    }
    width = Math.max(gridWidth, width);
    height += height ? 50 : 0;
    grid.forEach((n, i) => {
      const box = nodes.get(n.id);
      box.x = (i % columns) * (cardWidth + 26) + cardWidth / 2 + (width - gridWidth) / 2;
      box.y = height + 42 + Math.floor(i / columns) * 108;
    });
    height += Math.ceil(grid.length / columns) * 108 - 24;
  }
  // Use a vertical tangent at forks so that arrows point into the port.
  for (const edge of edges) {
    const a = nodes.get(edge.data.from),
      b = nodes.get(edge.data.to);
    const d = vertical ? b.y - a.y - (b.height + a.height) / 2 : b.x - a.x - cardWidth;
    const parallel = edges.some(
      (other) =>
        other !== edge &&
        ((edge.data.from === other.data.to && edge.data.to === other.data.from) ||
          (edge.data.from === other.data.from && edge.data.to === other.data.to)),
    );
    if (d > 0 && d <= 100 && edge.points.length === 3 && !parallel) {
      if (vertical) {
        const y1 = a.y + a.height / 2,
          y2 = b.y - b.height / 2 - 3;
        edge.path = `M${a.x} ${y1} C${a.x} ${y1 + d * 0.56},${b.x} ${y2 - d * 0.56},${b.x} ${y2}`;
      } else {
        const x1 = a.x + cardWidth / 2,
          x2 = b.x - cardWidth / 2 - 3;
        edge.path = `M${x1} ${a.y} C${x1 + d * 0.56} ${a.y},${x2 - d * 0.56} ${b.y},${x2} ${b.y}`;
      }
      edge.x = (a.x + b.x) / 2;
      edge.y = (a.y + b.y) / 2 + (vertical ? (a.height - b.height) / 4 : 0);
    } else edge.path = curve(edge.points);
  }
  return { width, height, nodes, edges, compact };
}

function curve(points) {
  let path = `M${points[0].x} ${points[0].y}`;
  for (let i = 1; i < points.length - 1; i++) {
    const p = points[i],
      n = points[i + 1];
    path += ` Q${p.x} ${p.y} ${(p.x + n.x) / 2} ${(p.y + n.y) / 2}`;
  }
  return path + ` L${points.at(-1).x} ${points.at(-1).y}`;
}
function card(n, box) {
  const { x, y, width: w, height: h, lines, kids } = box;
  const [fg, bg] = themes[n.kind];
  return `<g class="card" data-id="${n.id}" transform="translate(${x - w / 2} ${y - h / 2})" role="button" tabindex="0" aria-label="${esc(n.label)}">
 <title>${esc(n.label)}</title>
 <rect class="halo" x="-3" y="-3" width="${w + 6}" height="${h + 6}" rx="15" fill="none"/>
 <rect class="box" width="${w}" height="${h}" rx="12"/>
 <rect x="15" y="${h / 2 - 18}" width="36" height="36" rx="10" fill="${bg}"/>
 <path d="${icons[n.kind]}" transform="translate(23 ${h / 2 - 10}) scale(.84)" fill="none" stroke="${fg}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
 <text x="63" y="24" fill="${fg}" font-weight="650" font-size="10.5" letter-spacing="1.2">${t(n.kind).toUpperCase()}</text>
 ${lines.map((line, i) => `<text x="63" y="${46 + i * 18}" fill="#162637" font-weight="600" font-size="15">${esc(line)}</text>`).join("")}
 ${
   kids
     ? `<g transform="translate(${w - 47} ${h / 2 - 11})" class="toggle" data-expand="${n.id}"><title>${t("expand")}</title>
 <rect width="36" height="22" rx="6" fill="#F3F6F8" stroke="#E0E6EA"/><text x="18" y="15" text-anchor="middle" fill="#48586C" font-weight="600" font-size="12">+${kids}</text></g>`
     : ""
 }
 </g>`;
}
const svgStyle = `
text{font-family:${font}}
.card{cursor:pointer}
.card .box{fill:#fff;stroke:#CFD9DF;stroke-width:1.25;filter:drop-shadow(0px 2px 2px rgba(35,53,63,.055))}
.card.selected .box,.card.traced .box,.card:hover .box{stroke:#07816E;stroke-width:2}
.card.selected .halo{stroke:#B6E7D9;stroke-width:5}
.card .toggle:hover rect{fill:#DAF5ED;stroke:#07816E}
.card:focus-visible{outline:2px solid #038575;outline-offset:5px}
.edge path{stroke:#94A5B1;stroke-width:1.65;fill:none;marker-end:url(#arrow)}
.edge.hot path{stroke:#148E7C;stroke-width:2.2;marker-end:url(#arrowActive)}
.edge.hot rect{stroke:#9CD9CA;fill:#F0FEF9}
.edge.hot text{fill:#006A59}
.dim{opacity:.27}`;
function draw(model, plan) {
  const marker = (id, color) =>
    `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L10 5L0 10Z" fill="${color}"/></marker>`;
  return (
    `<defs>${marker("arrow", "#94A5B1")}${marker("arrowActive", "#148E7C")}</defs>` +
    plan.edges
      .map(
        (e) => `<g class="edge" data-a="${e.data.from}" data-b="${e.data.to}">
 <title>${esc([t(e.data.kind), e.data.label].filter(Boolean).join(" · "))}</title>
 <path d="${e.path}" ${e.data.kind === "inferred" ? 'stroke-dasharray="6 5"' : ""}/>
 ${
   e.shortLabel
     ? `<rect x="${e.x - e.width / 2}" y="${e.y - 11}" width="${e.width}" height="22" fill="#FFFFFF" stroke="#DCE2E6" rx="10"/>
 <text x="${e.x}" y="${e.y + 4}" fill="#425366" font-size="12" font-weight="600" text-anchor="middle">${esc(e.shortLabel)}</text>`
     : ""
 }</g>`,
      )
      .join("") +
    model.nodes.map((n) => card(n, plan.nodes.get(n.id))).join("")
  );
}
function svgFile(elem, plan) {
  const clone = elem.cloneNode(true);
  clone.removeAttribute("transform");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${Math.ceil(plan.width + 64)}" height="${Math.ceil(plan.height + 64)}" viewBox="-32 -32 ${plan.width + 64} ${plan.height + 64}"><style>${svgStyle}</style><rect x="-32" y="-32" width="100%" height="100%" fill="#F8FAFB"/>${clone.outerHTML}</svg>`;
}
function mermaid(model, vertical) {
  const safe = (s) =>
    [...s].map((c) => (/[&"#<>{}|\\\x00-\x1f]/.test(c) ? "#" + c.codePointAt(0) + ";" : c)).join("");
  const ids = new Map(model.nodes.map((n, i) => [n.id, "v" + i]));
  return [
    vertical ? "flowchart TD" : "flowchart LR",
    ...model.nodes.map((n) => {
      const [l, r] = n.kind === "decision" ? ['{"', '"}'] : ['["', '"]'];
      return "    " + ids.get(n.id) + l + safe(n.label) + r;
    }),
    ...model.edges.map(
      (e) =>
        "    " +
        ids.get(e.from) +
        (e.kind === "inferred" ? " -.->" : " -->") +
        (e.label ? '|"' + safe(e.label) + '"|' : "") +
        " " +
        ids.get(e.to),
    ),
    "",
  ].join("\n");
}
