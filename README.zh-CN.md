# SkillToGraph

[English](README.md) · [在线图集](https://common-player.github.io/SkillToGraph/zh.html) · [下载技能包](https://github.com/Common-Player/SkillToGraph/releases/latest/download/skill-to-graph.zip)

给出一个 Skill 目录、`SKILL.md` 文件或公开 GitHub 链接，生成一份能离线打开的交互图。选中判断节点，可以看到有哪些分支、每条分支在什么条件下生效，以及对应的原始指令和代码。

[![SkillToGraph 用交互图解释自己如何生成 HTML](docs/self.zh.png)](https://common-player.github.io/SkillToGraph/self.zh.html)

## 6 个热门 Skill，17 条推演路径

这些案例选自 [skills.sh 榜单](https://www.skills.sh/)。左列打开全图，右列直接进入一个场景。每个节点都可以跳到上游 GitHub 仓库中对应版本的源码行。

| Skill | 从一个问题开始 |
| --- | --- |
| [Find Skills](https://common-player.github.io/SkillToGraph/maps/find-skills.zh.html) | [搜不到合适的技能怎么办？](https://common-player.github.io/SkillToGraph/maps/find-skills.zh.html?path=3) |
| [Agent Browser](https://common-player.github.io/SkillToGraph/maps/agent-browser.zh.html) | [为什么打开新页面后，原来的按钮编号可能失效？](https://common-player.github.io/SkillToGraph/maps/agent-browser.zh.html?path=2) |
| [Frontend Design](https://common-player.github.io/SkillToGraph/maps/frontend-design.zh.html) | [客户明确要求卡片布局时，设计应该保留什么？](https://common-player.github.io/SkillToGraph/maps/frontend-design.zh.html?path=1) |
| [Grilling](https://common-player.github.io/SkillToGraph/maps/grilling.zh.html) | [跨设备同步的决定会引出什么追问？](https://common-player.github.io/SkillToGraph/maps/grilling.zh.html?path=3) |
| [Remotion Best Practices](https://common-player.github.io/SkillToGraph/maps/remotion-best-practices.zh.html) | [在已有项目里，如何触发 MP4 导出？](https://common-player.github.io/SkillToGraph/maps/remotion-best-practices.zh.html?path=2) |
| [Vercel React Best Practices](https://common-player.github.io/SkillToGraph/maps/vercel-react-best-practices.zh.html) | [加载用户资料时，哪些请求可以一起发？](https://common-player.github.io/SkillToGraph/maps/vercel-react-best-practices.zh.html?path=2) |

以上图谱由本项目独立解读，保留原创标注和源码链接。虚线表示推断出的关系。图中场景均为静态推演，未运行目标技能。

## 从这张图开始

在浏览器中打开 [SkillToGraph 自己的实现图](https://common-player.github.io/SkillToGraph/self.zh.html)，可以对照完整的指令和代码阅读。

1. 选择 **路径推演 → 生成这张中文图**，用左右方向键逐步查看。
2. 退出路径推演，点击 **按源码编写语义图** 右侧的 **+4**，展开快照、源码定位、节点标注和场景设计。
3. 选择 **图谱校验通过？**，查看校验出错后如何回到原始文件修正。
4. 点击 **查看全文**，再点击带链接的行号，从源码返回对应节点。

| 视图 | 可以看到什么 |
| --- | --- |
| 能力概览 | 按功能拆分的能力和规则 |
| 执行逻辑 | 关键判断、工具调用、异常处理和输出 |
| 实现架构 | 脚本、参考文档和其他文件之间的引用 |

按 `/` 搜索节点，拖动画布平移，滚轮或双指缩放，按 `F` 查看全图。**导出** 可以保存当前图的 SVG、Mermaid 文本，或包含全部视图的 JSON。

## 作为 Skill 使用

通过 [skills CLI](https://www.skills.sh/docs/cli) 安装。

```sh
npx skills add Common-Player/SkillToGraph --skill skill-to-graph
```

手动安装时，将 [`skills/skill-to-graph`](skills/skill-to-graph) 整个目录放进 Agent 的技能目录。若项目使用 `.agents/skills`，在仓库根目录执行以下命令，先把 `PROJECT` 设为目标项目路径。

```sh
mkdir -p "${PROJECT:?Set PROJECT first}/.agents/skills"
cp -R skills/skill-to-graph "$PROJECT/.agents/skills/"
```

下面是可以在已加载该技能的会话里使用的请求。

> 用 $skill-to-graph 分析 ./examples/release-notes，画一张中文交互图，重点展示遇到破坏性更新时如何处理。

当前 Agent 负责理解条件、补充场景、解释实现。Python 脚本负责读取快照、检查节点与源码行号、填充缺失的视图并生成 HTML。无需单独配置模型密钥。

## 直接运行

需要 Python 3.10 或更高版本。渲染过程不需要安装第三方 Python 包或启动服务器。

```sh
STG=skills/skill-to-graph/scripts/skill_to_graph.py

# 快速查看一个本地 Skill 的结构
python3 "$STG" examples/release-notes --lang zh -o out/outline.html

# 查看公开 GitHub 仓库中的某个 Skill
python3 "$STG" https://github.com/anthropics/skills/tree/main/skills/pdf -o out/pdf.html

# 使用现成的中文语义标注，复现上面的交互图
python3 "$STG" skills/skill-to-graph --graph examples/self.zh.graph.json \
  --lang zh --json out/self.json -o out/self.html
```

直接运行时，程序通过 Markdown 标题、编号、常见条件句和文件引用提取结构。独立规则可以并列显示。遇到隐含条件或复杂业务逻辑，建议交给 Agent 分析，或按[图谱格式](skills/skill-to-graph/references/graph.md)补充标注。**路径推演基于指令和代码，无法证明一次真实运行经过了哪些节点。**

| 参数 | 用途 |
| --- | --- |
| `--lang zh`、`--lang en` | 切换界面语言。节点文本沿用原文或语义标注。 |
| `--view overview`、`workflow`、`architecture` | 选择打开时的视图。 |
| `--inspect` | 列出文件和指纹。加上 `SKILL.md --range 1:30` 可打印带行号的片段。 |
| `--snapshot PATH` | 仅保存一次快照。后续用 `--from-snapshot PATH` 代替目标路径。 |
| `--graph PATH` | 使用自定义图谱。也可传入从相同源码导出的 JSON。 |
| `--no-source` | 不嵌入完整源文件，保留文件名和行号。 |
| `--force` | 允许覆盖已有输出。默认拒绝覆盖。 |

## 范围与隐私

- 一次分析一个含 `SKILL.md` 的目录。支持公开 GitHub 仓库、目录和 `SKILL.md` 文件链接。分支名中的斜杠需要写成 `%2F`。私有仓库或压缩包超过 32 MiB 时，使用本地副本。
- 最多读取 256 个 UTF-8 文本文件，单文件不超过 256 KiB，总计不超过 4 MiB。跳过符号链接、隐藏条目、第三方依赖、二进制文件和部分敏感文件名。可在 **图谱信息** 查看提示。特别密集的图会切换为网格，选中节点后可在右侧查看关系。
- **默认 HTML 和快照包含源码。** 程序会遮盖部分常见凭据格式，分享前仍要检查。即使用 `--no-source`，标题、摘要和 JSON 也可能引用原文。请把私有项目的输出保存在公开仓库外。
- 程序不会执行目标脚本。读取 GitHub 链接时会下载公开 ZIP。生成后可离线阅读，点击 GitHub 源码链接时才会打开外部页面。

## 测试与打包

```sh
python3 -m unittest discover -s tests
python3 tools/build.py
python3 tools/showcase.py
```

打包脚本生成 `dist/skill-to-graph.zip`，再将它解压到临时目录，用包内的脚本重新生成两个示例。修改源码后，请同步检查[中文示例标注](examples/self.zh.graph.json)中的行号。图集脚本从[双语标注和文件索引](examples/showcase)离线生成 12 个案例页面。浏览器交互测试和第三方组件说明见 [English README](README.md#develop)。
