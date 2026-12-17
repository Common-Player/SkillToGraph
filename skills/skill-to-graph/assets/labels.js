const content = JSON.parse(document.getElementById("data").textContent);
const { graph, files } = content;
let lang = content.lang;
const strings = {
  dense: ["Dense graph · Select a node to see its connections", "图谱较密集，点击节点查看连接"],
  limited: ["Some links hidden · Collapse groups to simplify", "部分连线已隐藏，收起分组可简化视图"],
  workflow: ["Workflow", "执行逻辑"],
  overview: ["Overview", "能力概览"],
  architecture: ["Architecture", "实现架构"],
  input: ["Input", "输入"],
  output: ["Output", "输出"],
  step: ["Step", "步骤"],
  script: ["Script", "脚本"],
  group: ["Group", "分组"],
  rule: ["Check", "规则"],
  file: ["File", "文件"],
  resource: ["Resource", "资源"],
  skill: ["Skill", "技能"],
  decision: ["Decision", "判断"],
  tool: ["Tool", "工具"],
  flow: ["Flow", "流程"],
  contains: ["Contains", "包含"],
  reference: ["Reference", "引用"],
  inferred: ["Inferred", "推断"],
  search: ["Search nodes", "搜索节点"],
  empty: ["No matching nodes", "没有匹配的节点"],
  nodes: ["Nodes", "节点"],
  edges: ["Edges", "连线"],
  collapse: ["Collapse groups", "收起分组"],
  expand: ["Expand group", "展开分组"],
  close: ["Close", "关闭"],
  related: ["Connections", "关联节点"],
  next: ["Next steps", "后续步骤"],
  source: ["Source", "源码"],
  sourceOpen: ["Open source", "查看全文"],
  files: ["Source files", "源文件"],
  about: ["Graph info", "图谱信息"],
  export: ["Export", "导出"],
  help: ["Controls", "操作指南"],
  lang: ["切换到中文", "Switch to English"],
  plus: ["Zoom in", "放大"],
  minus: ["Zoom out", "缩小"],
  actual: ["Reset zoom", "原始大小"],
  fit: ["Fit diagram", "适应画布"],
  left: ["Toggle navigation", "显示或隐藏导航"],
  right: ["Toggle inspector", "显示或隐藏详情"],
  focus: ["Focus mode", "专注模式"],
  legend: ["Legend", "图例"],
  path: ["Trace path", "路径推演"],
  back: ["Previous step", "上一步"],
  forward: ["Next step", "下一步"],
  pathsNote: ["These are possible paths, not recordings.", "根据指令推演，未实际执行。"],
  select: ["Node details", "节点详情"],
  hide: ["Source text omitted", "未嵌入源码"],
  line: ["Line", "行"],
  graphjson: ["Graph JSON", "图谱 JSON"],
  svg: ["SVG diagram", "SVG 图"],
  mermaid: ["Mermaid diagram", "Mermaid 图"],
  click: [
    "Select a node for its source and connections. Double-click a group to expand it.",
    "点击节点查看源码和关联，双击分组可展开。",
  ],
  move: ["Drag the canvas to pan. Zoom with the wheel or pinch.", "拖动画布平移，滚轮或双指捏合缩放。"],
  explain: [
    "Static reading of the skill. Arrows show the relationships described in each view. Dashed lines mark inferences. No target scripts were run.",
    "图谱基于静态分析，箭头表示当前视图中的关系，虚线代表推断。未执行目标脚本。",
  ],
  curated: ["Authored view", "语义标注"],
  auto: ["Static outline", "静态解析"],
  view: ["View", "视图"],
  privacy: [
    "This HTML includes source text. Review it before sharing.",
    "本页内含源文件，分享前请检查内容。",
  ],
  private: [
    "Source text was excluded. Labels and descriptions may still contain excerpts.",
    "本页未嵌入源文件，标题和描述仍可能含有原文片段。",
  ],
  warn: ["Notes", "提示"],
  searchFile: ["Find a file", "查找文件"],
  sourceHelp: ["Select a numbered line to locate its node.", "点击行号可跳转到对应节点。"],
  jump: ["Locate node", "定位节点"],
  github: ["Open on GitHub", "在 GitHub 查看"],
  viewAll: ["View full file", "查看全文"],
  more: ["Show more", "显示更多"],
  all: ["All", "全部"],
  shortcuts: ["Keyboard shortcuts", "快捷键"],
  origin: ["Source location", "来源"],
  lineage: ["Part of", "所属分组"],
};
function t(k) {
  return strings[k]?.[lang === "zh" ? 1 : 0] ?? k;
}
const $ = (sel) => document.querySelector(sel);
const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch],
  );
function tip(el, str) {
  el.title = str;
  el.setAttribute("aria-label", str);
}
function button(action, icon, label = "", data = "", hint = t(action)) {
  return `<button data-action="${action}" data-key="${esc(data)}" aria-label="${esc(hint)}" title="${esc(hint)}">${icon ? glyph(icon, 16) : ""}${label}</button>`;
}
