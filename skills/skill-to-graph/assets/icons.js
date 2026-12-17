// Small, single-stroke icons double as glyphs in exported SVG diagrams.
const icons = {
  overview: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  workflow: "M3 3h7v6H3zM14 15h7v6h-7zM7 9v6q0 3 3 3h4M10 6h5q3 0 3 3v2",
  architecture: "M9 3h6v5H9zM2 16h6v5H2zM16 16h6v5h-6zM12 8v4M5 16v-4h14v4",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2q-2 1-2 3M12 17h.01",
  lang: "M2 5h12M8 2v3M12 5c0 4-4 9-9 11M5 8q2 4 6 6M12 21l5-12 5 12M14 17h6",
  export: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  folder: "M3 5h7l2 3h9v11H3z",
  cube: "M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5M12 12v10M7 5l9 5",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5M12 7h.01",
  right: "m9 6 6 6-6 6",
  left: "m15 6-6 6 6 6",
  down: "m6 9 6 6 6-6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  close: "M6 6l12 12M6 18 18 6",
  panelL: "M3 4h18v16H3zM9 4v16",
  panelR: "M3 4h18v16H3zM15 4v16",
  fit: "M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6M9 9h6v6H9z",
  plus: "M5 12h14M12 5v14",
  minus: "M5 12h14",
  maximize: "M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6",
  minimize: "M10 4v6H4m16 0h-6V4M4 14h6v6m4 0v-6h6",
  link: "M8 16 16 8m-4-2 2-2a4.2 4.2 0 0 1 6 6l-3 3M7 11l-3 3a4.2 4.2 0 0 0 6 6l2-2",
  source: "M9 6l-6 6 6 6M15 6l6 6-6 6",
  json: "M9 3H7q-2 0-2 3v3l-2 3 2 3v3q0 3 2 3h2M15 3h2q2 0 2 3v3l2 3-2 3v3q0 3-2 3h-2",
  svg: "M3 4h18v16H3zM4 17l5-5 4 4 4-5 4 4M10 9H9",
  open: "M10 5H4v15h15v-6M14 4h6v6M20 4 10 14",
  path: "M7 5a2 2 0 1 1-4 0 2 2 0 1 1 4 0M21 19a2 2 0 1 1-4 0 2 2 0 1 1 4 0M7 5h9a3.5 3.5 0 0 1 0 7H8a3.5 3.5 0 0 0 0 7h9",
  skill: "M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5M12 12v10",
  group: "M2 7l10-5 10 5-10 5zM3 12l9 5 9-5M3 17l9 5 9-5",
  input: "M3 12h12m-5-5 5 5-5 5M13 4h7v16h-7",
  output: "M10 4H4v16h6M9 12h12m-5-5 5 5-5 5",
  decision: "M12 2 2 12l10 10 10-10zM12 7v5m0 4h.01",
  tool: "M14 4a6 6 0 0 0-4 8L3 19l2 2 7-7a6 6 0 0 0 8-8l-4 4-3-3 3-3z",
  step: "M3 4h18v16H3zM8 9h8M8 14h5",
  script: "M3 4h18v16H3zM7 9l3 3-3 3M13 15h4",
  file: "M5 2h9l5 5v15H5zM13 2v6h6M9 12h6m-6 4h4",
  rule: "M12 3 4 6v6q0 6 8 10 8-4 8-10V6zM8 12l3 3 5-6",
  resource: "M3 4h6l3 3h9v13H3zM3 10h18",
  collapse: "M6 3l6 6 6-6M6 21l6-6 6 6",
};
const themes = {
  input: ["#087961", "#DDF6EC"],
  output: ["#05735A", "#DDF6EC"],
  decision: ["#AB5A08", "#FFF0D1"],
  script: ["#7351CA", "#F0EAFF"],
  step: ["#3561BC", "#E8F0FF"],
  rule: ["#A44073", "#FCE8F2"],
  tool: ["#6A4DC7", "#EFE9FF"],
  file: ["#40618D", "#E6EFF9"],
  resource: ["#975811", "#FAEDD8"],
  group: ["#4260BE", "#EBEFFF"],
  skill: ["#057463", "#E1F4EF"],
};
function glyph(icon, size = 18) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[icon]}"/></svg>`;
}
function badge(kind, big = false) {
  const [fg, bg] = themes[kind];
  return `<span class="badge${big ? " big" : ""}" style="background:${bg};color:${fg}">${glyph(kind, big ? 20 : 15)}</span>`;
}
