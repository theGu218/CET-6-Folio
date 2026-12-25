# CET-6 Coach 前端改版规格：纸 · 墨 · 荧光笔

> **写给执行改版的 AI / 开发者。** 读完这一份就能动手，不需要翻历史对话。
> 本文只规定**外观与排版**。业务逻辑、接口、快捷键行为一律不变。
> 适用代码：`frontend/`（Vue 3 + Vite）。文档日期：2026-12-25。

---

## 0. 先读这里：硬约束

1. **只改外观**：只动 `<style>`、模板里的类名 / 包裹结构 / 静态文案。不改 `<script>` 里的业务逻辑、接口调用、事件名、快捷键。
2. **不加依赖**：不引入 UI 库、图标库、CSS 框架、网络字体。字体只用 Windows 自带的（见 §2.2）。
3. **不改后端**：`api/`、`services/`、`repositories/` 一行都不动。页面上展示的数据只能来自现有接口字段（见 §4 各页的“数据映射”）。**字段不存在就不显示，不准编造。**
4. **测试锚点不能坏**：§6 列出的类名、按钮文字、标题文字被 `tests/browser_smoke.cjs` 依赖，必须原样保留。
5. **分步做**：按 §7 的顺序一步一步来。每步做完都要跑 §7 的验证命令并截图给用户看，用户确认后再做下一步。
6. **颜色只走变量**：组件里不再写死十六进制颜色。现有组件里写死的颜色要换成 §2 的变量。目前写死颜色的数量：ReadingView 19、HomeView 18、ArticleViewer 15、StatsSettingsView 9、VocabRecall 7、WordLibrary 6、App 3、PronounceButton 3、WordPopover 2、VocabView 1。

---

## 1. 设计理念（一句话版）

**像在一张好纸上背单词。** 暖白纸面，墨色文字，一支荧光笔只划真正的重点。

| 原则 | 具体做法 |
| --- | --- |
| 克制用色 | 全站主色就是“墨”（近黑）。主按钮是黑底白字。**没有蓝色主色，没有渐变。** |
| 荧光笔只划重点 | 黄色只用在两处：① 单词在例句里的位置；② 阅读题的原文依据。其他地方不准用黄色做装饰。 |
| 英文用衬线体 | 单词、音标、例句、阅读原文、题干、选项用 Georgia。中文与界面控件用无衬线（微软雅黑 / Segoe UI）。 |
| 层级靠字号，不靠颜色 | 大标题、正文、辅助说明三档。少用徽章，不同时出现 3 个以上彩色元素。 |
| 用细线代替阴影 | 卡片 = 浅色底 + 1px 细边框，阴影几乎看不见。只有浮层（弹窗、查词卡）有明显阴影。 |
| 一屏一个焦点 | 首页焦点是“今日还剩几个词 + 开始背词按钮”；背词页焦点是单词本身；阅读页焦点是原文。 |

**反面清单（不要做）**：渐变进度条、大面积彩色卡片、装饰性插画 / SVG 几何图案、霓虹或高饱和色、到处的药丸徽章、emoji、`box-shadow` 叠两三层的“浮起”卡片。

---

## 2. 设计令牌（第一步就替换）

### 2.1 颜色：保留旧变量名，换新值

**关键策略**：现有组件已大量使用 `--primary`、`--surface`、`--muted` 等变量（`--muted` 59 处、`--primary` 54 处……）。**保留这些变量名、只换值**，全站就会自动换肤；再加几个新变量。

把 `frontend/src/style.css` 里的 `:root { ... }` 整块替换为：

```css
:root {
  /* —— 纸 —— */
  --bg: #F5F3EE;              /* 应用底色：暖纸 */
  --surface: #FFFEFB;         /* 卡片：更亮的纸 */
  --surface-subtle: #EFECE5;  /* 凹陷 / 悬停 / 次级底色 */

  /* —— 墨 —— */
  --ink: #1D1C1A;             /* 主文字 */
  --ink-secondary: #4A4741;   /* 次级文字 */
  --muted: #8A857B;           /* 辅助说明（仅 ≥12px 文字使用） */

  /* —— 线 —— */
  --border: #E5E0D5;
  --border-strong: #D5CEBF;

  /* —— 主色 = 墨（旧名保留，组件无需改名） —— */
  --primary: #1D1C1A;
  --primary-hover: #33312D;
  --primary-soft: #EFECE5;    /* 原来的浅蓝底，现在是浅纸灰 */
  --primary-ring: rgba(29, 28, 26, 0.18);

  /* —— 荧光笔（新增） —— */
  --marker: #F7DA7A;          /* 单词高亮 */
  --marker-soft: #FBEFC4;     /* 原文依据底色 */
  --marker-strong: #E2BE50;   /* “今日新词”等需要黄色实心的小面积元素 */

  /* —— 语义色：降低饱和度（旧名保留） —— */
  --green: #4E7A5B;  --green-soft: #EEF3EC;  --green-border: #C7D6C8;   /* 认识 / 正确 / 已掌握 */
  --amber: #A9772A;  --amber-soft: #F7F0E1;  --amber-border: #E3D2AE;   /* 模糊 / 提醒 */
  --red:   #B0523C;  --red-soft:   #F7ECE8;  --red-border:   #E2C2B8;   /* 忘记 / 错误 / 危险操作 */

  /* —— 形状 —— */
  --radius-sm: 8px;
  --radius-md: 10px;
  --radius-lg: 14px;

  /* —— 阴影：几乎不用 —— */
  --shadow-sm: 0 1px 2px rgba(29, 28, 26, 0.04);
  --shadow-card: 0 1px 2px rgba(29, 28, 26, 0.03);
  --shadow-float: 0 10px 30px rgba(29, 28, 26, 0.16), 0 2px 6px rgba(29, 28, 26, 0.06);

  /* —— 布局 —— */
  --sidebar-width: 232px;
  --sidebar-rail: 68px;

  /* —— 字体（见 2.2） —— */
  --font-sans: "Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", sans-serif;
  --font-serif: Georgia, Cambria, "Times New Roman", "Microsoft YaHei UI", serif;
  --font-num: Cambria, Georgia, serif;
}
```

> [!IMPORTANT]
> `--primary` 现在是近黑色。组件里凡是“用 `--primary` 当文字色表示强调”的地方，会自动变成墨色，这是预期效果。凡是“`--primary` 当背景 + 白字”的地方（主按钮、当前题号）会变成黑底白字，也是预期效果。

### 2.2 字体

| 变量 | 用途 | 说明 |
| --- | --- | --- |
| `--font-sans` | 全部中文、按钮、标签、表单、导航 | 已是 body 默认字体 |
| `--font-serif` | **英文内容**：单词、音标、例句、阅读原文、题干、选项文字、品牌名 “CET-6 Coach” | Georgia 的英文很好看 |
| `--font-num` | **大号数字**：倒计时、统计数字、进度 “12 / 30”、题号、段落编号 | Georgia 的数字高低错落（旧式数字），做数据会显得不齐，所以数字改用 Cambria |

规则：
- 带 `lang="en"` 的英文内容块，一律 `font-family: var(--font-serif)`。
- 中文**不用**衬线（Windows 自带的宋体放大后不好看）。
- 不新增字体文件。

### 2.3 字号阶梯（只用这几档）

| 用途 | 字号 / 字重 | 字体 |
| --- | --- | --- |
| 背词大单词 `.headword` | 72–76px / 400，字距 -0.025em，行高 1 | serif |
| 页面问候 / 大标题 | 28–30px / 700，字距 -0.02em | sans（其中的数字用 `--font-num`） |
| 统计大数字 | 32–36px / 400，字距 -0.02em | num |
| 倒计时数字 | 48–52px / 400 | num |
| 卡片标题 | 15–18px / 600–700 | sans |
| 阅读原文 | 17–18px，行高 1.75–1.8 | serif |
| 题干 | 19px，行高 1.5 | serif |
| 例句 | 20px，行高 1.6 | serif |
| 正文 / 按钮 | 14px（大按钮 15px） | sans |
| 辅助说明 | 12–13px，颜色 `--muted` | sans |

最小字号 12px。

---

## 3. 全局组件样式（`style.css`）

保留现有类名（组件里有 164 处在用），只改样式。下面是目标样式，直接替换对应规则。

```css
html, body { background: var(--bg); color: var(--ink); }

/* 卡片：细边框，几乎无阴影 */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: none;
}

/* 按钮 */
.btn {
  height: 40px; padding: 0 18px;
  border-radius: var(--radius-md);
  font-size: 14px; font-weight: 600;
  border: 1px solid var(--border-strong);
  background: var(--surface); color: var(--ink);
  transition: background-color .15s ease, border-color .15s ease, transform .1s ease;
}
.btn:enabled:hover { background: var(--surface-subtle); border-color: var(--border-strong); color: var(--ink); }
.btn:enabled:active { transform: translateY(1px); }

.btn-primary { background: var(--ink); border-color: var(--ink); color: #FFFEFB; }
.btn-primary:enabled:hover { background: var(--primary-hover); border-color: var(--primary-hover); color: #FFFEFB; }

.btn-soft { background: var(--surface-subtle); border-color: transparent; color: var(--ink); }
.btn-soft:enabled:hover { background: #E6E2D9; border-color: transparent; color: var(--ink); }

.btn-ghost { background: transparent; border-color: transparent; color: var(--ink-secondary); }
.btn-ghost:enabled:hover { background: var(--surface-subtle); color: var(--ink); }

.btn-danger { background: var(--surface); border-color: var(--red-border); color: var(--red); }
.btn-danger:enabled:hover { background: var(--red-soft); border-color: var(--red-border); color: var(--red); }

.btn-sm { height: 32px; padding: 0 12px; font-size: 13px; border-radius: var(--radius-sm); }
.btn-lg { height: 46px; padding: 0 22px; font-size: 15px; border-radius: var(--radius-md); }

/* 输入 */
.input, .select { border: 1px solid var(--border-strong); background: var(--surface); border-radius: var(--radius-sm); }
.input:focus, .select:focus { border-color: var(--ink); box-shadow: 0 0 0 3px var(--primary-ring); }

/* 徽章 → 安静的“标签” */
.badge {
  height: 24px; padding: 0 10px; border-radius: 999px;
  font-size: 12px; font-weight: 500;
  background: var(--surface-subtle); color: var(--ink-secondary);
  border: 0;
}
.badge-primary { background: var(--surface-subtle); color: var(--ink-secondary); }   /* 不再是蓝色 */
.badge-green  { background: var(--green-soft); color: var(--green); }
.badge-amber  { background: var(--amber-soft); color: var(--amber); }
.badge-red    { background: var(--red-soft);   color: var(--red); }

/* 进度条：纯色，无渐变 */
.progress-track { height: 6px; border-radius: 3px; background: var(--surface-subtle); }
.progress-fill  { background: var(--ink); border-radius: 3px; }
.progress-fill.green { background: var(--green); }

/* 键帽 */
kbd { border: 1px solid currentColor; border-radius: 5px; opacity: .55; font-size: 11px; }

/* 焦点 */
:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }

/* 滚动条 */
::-webkit-scrollbar-thumb { background: var(--border-strong); }
::-webkit-scrollbar-thumb:hover { background: var(--muted); }
```

**新增两个工具类**（放在 `style.css` 末尾）：

```css
/* 荧光笔：用于单词在例句中的位置 */
.hl {
  background: linear-gradient(transparent 0 28%, var(--marker) 28% 88%, transparent 88%);
  padding: 0 .12em;
  -webkit-box-decoration-break: clone; box-decoration-break: clone;
  color: inherit;
}
/* 数字字体 */
.num { font-family: var(--font-num); font-variant-numeric: tabular-nums lining-nums; }
```

---

## 4. 各页面规格

下面的线框图用 ASCII 表示位置关系。尺寸以 1280×800 窗口为基准。

### 4.1 外壳与侧栏 —— `App.vue`

```
┌──────────────┬──────────────────────────────────────────┐
│ [6] CET-6 Coach│                                          │
│     六级词汇·真题精读│              主工作区                  │
│              │                                          │
│ ⌂ 今日学习 ←白底细框│                                          │
│ ▢ 核心背词     │                                          │
│ ▯ 真题阅读     │                                          │
│ ‖ 统计与设置   │                                          │
│              │                                          │
│ ──────────── │                                          │
│ 连续学习 7 天  │                                          │
│ ▬▬▬▬▬▬▬(黄)   │                                          │
└──────────────┴──────────────────────────────────────────┘
```

- **侧栏背景与页面同色**（`--bg`），不再是白色面板，只用右侧 1px `--border` 分隔。宽 232px，内边距 `28px 18px 22px`。
- **品牌标识**：32×32、圆角 9px 的墨色方块，里面是白色 Georgia 斜体 “6”，底部有一条 3px 高的 `--marker` 黄线（像荧光笔划过）。用 CSS 实现，不要图片：

  ```css
  .brand-logo { width: 32px; height: 32px; border-radius: 9px; background: var(--ink); color: #FFFEFB;
    display: grid; place-items: center; font-family: var(--font-serif); font-style: italic; font-size: 19px; position: relative; }
  .brand-logo::after { content: ""; position: absolute; left: 7px; right: 7px; bottom: 7px; height: 3px; border-radius: 2px; background: var(--marker); }
  ```
  模板中把 `<img src="./book.svg?no-inline">` 替换为文字 `6`（`book.svg` 文件保留，不删）。品牌名 “CET-6 Coach” 用 `--font-serif` 17px 700。
- **导航项**：高 40px、圆角 9px、图标 18px + 文字 14px/500，颜色 `--ink-secondary`。
  - 悬停：背景 `--surface-subtle`。
  - **选中：白底（`--surface`）+ 1px `--border` 边框 + `--shadow-sm`，文字 `--ink` 600。** 不再是浅蓝底。
- **底部**：“连续学习 **7** 天”（数字用 `--font-num` 18px），下方 7 个小横条（高 6px、等宽、间距 5px），表示最近 7 天：学过 = `--ink`，没学 = `--border`，今天 = `--marker` 实心。
  - 数据：只有 `dashboard.streak`。最近 7 天是否学过用 `dashboard.weekly[i].minutes > 0 || words > 0 || questions > 0` 判断。如果 `weekly` 缺失，就只显示文字，不画横条。
- **考试计时提示**（`exam-alert-pill`）保留，改为白底 + `--red-border` 边框 + `--red` 文字。
- **收起状态**：宽 `--sidebar-rail`（68px），只显示品牌方块和图标。**进入“真题阅读”的做题工作台时建议默认收起**（现有 `sidebarCollapsed` 状态已经有，用 `toggle-sidebar` 事件即可，不新增逻辑）。
- 主工作区内边距：`38px 48px`；Toast 改为墨色底 `--ink`、圆角 10px。
- **`.nav-list` 类名必须保留**（测试用）。

### 4.2 首页 —— `HomeView.vue`

```
┌──────────────────────────────────────────────────────────┐
│ 12 月 23 日 · 星期三   ← 小字 muted                 距六级考试 │
│ 今日学习  ← h1 小号(见下)                              86 天 │
│ 晚上好，今天还剩 34 个词。 ← 大字 30px                         │
│ 到期复习还差 18 个，新词还差 16 个。先复习，再学新词。            │
├──────────────────────────────────────┬───────────────────┤
│ 今日背词  [间隔复习]                   │  已掌握             │
│                                      │  ┌─────────┐      │
│ ●到期复习   ●今日新词   ●待强化错词      │ ┌┤  312    │      │
│ 12 / 30    4 / 20      6             │ └┤ / 2163  │      │
│ ▬▬▬▬▬▬▬▬▬▬(墨)▬▬(黄)─────────────     │  └─────────┘      │
│ 今日进度 16 / 50                       │ (叠放的索引卡片)     │
│ [■ 继续今日背词 →] [专攻错词 6] 生词本 23 │  背景 surface-subtle │
├──────────────────┬──────────────┬─────┴───────────────┤
│ 真题阅读·上次读到   │ 词库进度       │ 近 7 天               │
│ 2023年6月·第1套   │ 312 /2163 已掌握│ 3 小时 12 分钟        │
│ 仔细阅读·Passage Two│ ▬▬(绿)▬▬▬(黄)── │ ▮ ▮ ▮ ▮ ▮ ▮ █(墨)   │
│ 本篇进度 2/5题     │ ●已掌握  312   │ 四 五 六 日 一 二 今   │
│ ▬▬▬▬────         │ ●学习中  486   │                     │
│ [继续精读本篇→] 错题8│ ●未学   1365  │                     │
└──────────────────┴──────────────┴─────────────────────┘
```

**头部**
- 第一行：日期 12px `--muted`（来自 `today.date`，格式化为“12 月 23 日 · 星期三”，星期用 JS `Date` 计算）。
- **必须保留一个内容为“今日学习”的 `<h1>`**（测试按标题名“今日学习”查找）。做法：`<h1 class="page-title">今日学习</h1>` 改为 13px、600、`--ink-secondary` 的小标题，放在日期旁边或下面。
- 问候语用 `<p class="greeting">`（不要用 h1），30px/700：`{时段}好，今天还剩 <span class="num">{剩余}</span> 个词。`
  - 时段：5–11 点“早上”，11–13 点“中午”，13–18 点“下午”，其余“晚上”。
  - 剩余 = `max(0, reviewTarget - vocab.reviews_today) + max(0, today.new_words_target - vocab.new_today)`（`reviewTarget` 沿用现有 `reviewTargetToday()`）。剩余为 0 时改为“今天的词背完了。”
- 副标题 14px `--ink-secondary`：按剩余数量拼一句话（如上图）。
- 右侧倒计时：小字“距六级考试” + `--font-num` 52px 数字 + “天”。整块仍然是按钮（点击进入设置），保留现有三种状态文案。去掉药丸外框。

**主卡“今日背词”**（`.hero-card`）
- 两栏：左侧内容，右侧 330px 的 `--surface-subtle` 面板（左侧 1px 分隔线）。卡片 `overflow: hidden`。去掉原来的渐变背景。
- 左侧：标题“今日背词” 18px/700 + 一个标签“间隔复习”。下面三列统计（列间距 44px）：
  - 每列：上方 12.5px `--muted` 文字，前面一个 7px 圆点（到期复习 = `--ink`，今日新词 = `--marker-strong`，待强化错词 = `--red`）；下方 `--font-num` 36px 数字，分母 16px `--muted`。
  - “待强化错词”只在 `vocab.wrong > 0` 时显示。
- 组合进度条：高 8px、最大宽 560px，一根条里两段：已复习（墨色）+ 已学新词（`--marker-strong`），段间 2px 间隔。下方 12px 文字“今日进度 X / Y”。
- 按钮行：主按钮 `btn btn-primary btn-lg`，**文案必须保持现有逻辑：“开始今日背词 / 继续今日背词 / 查看本轮总结”**（测试按 `/开始今日背词|继续今日背词/` 找按钮），后面跟右箭头图标。次按钮“专攻错词 N”用 `.btn`，“复习生词本 N”用 `.btn-ghost`。显示条件沿用现有 `v-if`。
- **删除** `.hero-visual` 里的整段装饰 SVG 和 `.hero-stat-float`。
- 右侧面板 = “叠放的索引卡片”：三张 228×150、圆角 12px 的白卡叠在一起（下面两张分别 `rotate(-7deg)`、`rotate(4deg)`，只露边）。最上面一张显示：
  - 小字“已掌握”，`--font-num` 34px 的 `vocab.mastered`，`/ {vocab.total}`；底部一行 11.5px `--muted`：左“核心词库”，右“{百分比}%”。
  - 面板左上角 12px `--muted` 标签。
  - **不要显示“下一个词”**：首页接口里没有当前单词数据，不准为此新增接口或编造单词。

**下排三卡**（`grid-template-columns: 1.15fr 1fr 1fr; gap: 18px`），卡片内边距 `22px 24px`：
1. **真题阅读**：小字“真题阅读 · 上次读到” → `reading.recent.exam_label`（16px/600）→ `reading.recent.title`（英文部分用 serif）→ 进度“本篇进度 X / Y 题” + 6px 墨色进度条 → 底部按钮。按钮文案与显示条件保持现有逻辑（“返回计时考试 / 继续精读本篇 / 开始真题阅读”，计时中用 `btn-danger`）。“全部 18 套真题”“错题本 (N)”放到同一行用 `.btn-ghost`。`reading.recent` 为空时显示“已完成 {completed} / {total} 套”。
2. **词库进度**：标题 → `--font-num` 32px `vocab.mastered` + 13px “/ {total} 已掌握” → 8px 组合条（已掌握 `--green` / 学习中 `--marker-strong` / 其余 `--surface-subtle`）→ 三行图例（圆点 + 名称 + 右对齐数字）。
   - “学习中”用 `dashboard.vocab.learning`（`VocabularyService.summary()` 有这个字段）。**实现前先在浏览器网络面板或接口返回里确认首页数据里确实有它**；没有就只画“已掌握 / 其余”两段，不要自己估算。
   - “未学” = `total - mastered - learning`（只有 learning 存在时才显示这一行）。
3. **近 7 天**：标题 → 合计时长（`weekly` 的 `minutes` 求和，格式“X 小时 Y 分钟”，不足 1 小时只写分钟）→ 7 根柱子（最大宽 22px、圆角 4px，颜色 `--border-strong`；今天 `--ink`）→ 底部星期标签，今天写“今”并加粗。悬停提示（`title`）沿用现有文案。无数据时保留现有空状态文案。

**旧版存档横幅**（`.legacy-banner`）：白底 + 1px `--border` + 左侧 3px `--marker` 竖条，文字 `--ink-secondary`，按钮 `btn-primary btn-sm`。

### 4.3 背词 —— `VocabView.vue`、`VocabRecall.vue`

**顶部栏**（`VocabView.vue` 的 `.vocab-bar`）

```
开始背词   全部词库   生词本   错词本   已斩词              (●)自动朗读  [今日复习 ▾] [↻]
━━━━━━                                                    
─────────────────────────────────────────────────────────────────────────
```
- 分段按钮 `.seg-tabs` 改为**下划线式文字标签**：无背景，间距 26px，未选 `--muted` 500，选中 `--ink` 600 + 底部 2px 墨色线；整行底部 1px `--border`。
- 右侧：自动朗读的 checkbox 改为 30×18 的拨动开关样式（纯 CSS 美化原生 checkbox，`@change` 逻辑不动）；下拉框用 `.select-sm`。

**单词卡**（`.recall-shell`）：宽 820px（`max-width: 820px; margin: 0 auto`），内边距 `26px 40px`，在剩余区域里垂直居中。

```
┌───────────────────────────────────────────────────────┐
│ 今日复习  ━━━━━━━━━━━━━━━━━──────────────   12 / 30   ☆ │
│                                                       │
│ [高频核心] [近3年真题出现 5 次]                           │
│ implement  (🔊)          ← 76px Georgia                 │
│ /ˈɪmplɪmənt/   v. n.     ← 18px serif，词性斜体 muted     │
│ - - - - - - - - - - - - - - - - - - - - - - - - - - - │
│ (回忆态) 提示区 / (详情态) 释义 + 真题原句                  │
│                                                       │
│ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐       │
│ │● 认识      [1]│ │● 模糊      [2]│ │● 忘记      [3]│       │
│ │  推迟下次复习   │ │  本轮稍后再现   │ │  很快重现      │       │
│ └─────────────┘ └─────────────┘ └─────────────┘       │
│        [H] 真题提示   [Z] 撤销   [X] 太简单   [S] 生词本      │
└───────────────────────────────────────────────────────┘
```

- **头部** `.recall-head`：左边模式名（纯文字 13px `--muted`，不用蓝色徽章）→ 中间 4px 细进度条（`flex: 1`）→ `.progress-num` 用 `--font-num` 15px（分子 `--ink`，“/ 30” `--muted`）→ 收藏按钮只显示星形图标；已收藏时星形填充 `--marker-strong`。
- **单词区** `.word-hero`：
  - 标签行（tier、真题次数）放在单词**上方**，用 `.badge`（浅纸灰）。
  - `.headword`：`--font-serif` 76px / 400 / 字距 -0.025em / 行高 1。**类名必须保留。**
  - 发音按钮（`PronounceButton.vue`）：38px 圆形、1px `--border-strong` 边框、图标 `--ink-secondary`，悬停 `--surface-subtle`；去掉写死的颜色。
  - 音标 `.phonetic`：serif 18px `--ink-secondary`；词性 `.pos-tag`：serif 斜体 `--muted`，左边距 14px，不要背景框。
  - 单词区下方一条 1px **虚线**（`--border-strong`）。
- **回忆态** `.recall-stage`（行为不变：默认不显示提示，按 H 或点按钮才显示）：
  - 未显示提示时：`.prompt-actions` 里的按钮用 `.btn-soft`；`.recall-tip` 放在一个“遮住的释义框”里：高 64px、1px 虚线 `--border-strong`、圆角 10px、文字居中 13px `--muted`，背景用极淡的斜纹：
    `background: repeating-linear-gradient(-45deg, transparent 0 8px, rgba(213,206,191,.18) 8px 9px);`
  - `.hint-box` 显示后：去掉彩色背景框，只留小字标题“真题语境”（12px `--muted`）+ 英文例句（serif 20px / 行高 1.6）+ 出处行。**例句里的目标词 `<mark>` 改用 §3 的 `.hl` 荧光笔样式**（给 `mark` 加 `class="hl"`，或在组件样式里让 `.sentence-en mark` 继承同样的规则）。
  - 出处 `.source-row`：12.5px `--muted`，底部 1px `--border-strong` 下划线，后面带一个右上箭头图标；悬停变 `--ink`。
- **详情态** `.detail-stage`：
  - `.rated-banner`：改成一行细条，不要大色块。左边 8px 语义色圆点（认识 = `--green`，模糊 = `--amber`，忘记 = `--red`），文字 13px。**“已评定：认识/模糊/忘记”这几个字必须保留**（测试会找“已评定：认识”）。撤销按钮在同一行右侧，用 `.btn-ghost .btn-sm`。
  - `.meaning-card`：背景 `--surface-subtle`、无边框、圆角 10px、内边距 `14px 18px`；`.block-label` 12px `--muted`；`.meaning-text` 17px/600 `--ink`。
  - `.examples-block`：每条例句 serif 18px，目标词用 `.hl`；`.sentence-zh` 13.5px `--ink-secondary`；`.source-tag` 与 `.jump-link` 同上面“出处”样式。例句之间用 1px `--border` 分隔，不要每条一个卡片。
  - `.notes-block`：搭配用 `.badge` 横向排列。
  - `.next-btn`：`btn-primary btn-lg`，靠右，键帽显示 Space。
- **评分按钮** `.rating-row` / `.rate-btn`（**两个类名都必须保留**）：
  - 三列等宽，间距 12px；每个按钮高 62px、圆角 12px、白底、1px `--border-strong` 边框、左对齐。
  - 内容：左边 9px 语义色圆点 → 中间两行文字（上：“认识” 15.5px/600 `--ink`；下：提示语 12px `--muted`，沿用 `ratingMeta[key].tip`）→ 最右键帽 1/2/3（颜色用语义色，透明度 .55）。
  - 悬停：背景换成对应的 `--green-soft / --amber-soft / --red-soft`，边框换成对应 `*-border`。**默认状态不要彩色底。**
- **辅助行** `.aux-row`：居中、间距 22px、12.5px `--muted`，每项“键帽 + 文字”，悬停变 `--ink`。
- **完成态** `.done-stage`：居中，大图标换成 48px 的 `--green` 描边勾，标题 22px/700，按钮按现有逻辑。

**词库** —— `WordLibrary.vue`
- 左列表 + 右详情两栏布局不变。列表行：单词 serif 17px，释义 13px `--ink-secondary`，行间 1px `--border` 分隔；选中行 `--surface-subtle` 底 + 左侧 3px 墨色竖条。
- 详情：单词 serif 40px；例句卡 `.ex-card` 去掉边框和阴影，改为左侧 2px `--border-strong` 竖线引用样式；例句目标词用 `.hl`。
- 搜索框：高 38px，左侧放大镜图标，聚焦时墨色边框 + `--primary-ring`。

### 4.4 真题阅读 —— `ReadingView.vue`、`ArticleViewer.vue`、`WordPopover.vue`

**做题工作台**（`.workspace-shell`）

```
┌────┬──────────────────────────────────────────────────────────────┐
│[6] │ ←  2023 年 6 月 · 第 1 套  仔细阅读  [选词|匹配|仔细]  [P.One|P.Two]   [学习|考试] Aa │
│    ├───────────────────────────────────────┬──────────────────────┤
│ ⌂  │ 01  Phonics, which involves sounding … │ [51] 52  53  54  55   │
│ ▢  │     …teach children to read. ▓But in  │                      │
│ ▯← │     many classrooms, this can be a   ▓│ 第 51 题               │
│ ‖  │     ▓dirty word…▓                       │ What do we learn …?   │
│    │                                       │ ┌(A)It is ill reputed┐│
│    │ 02  The consequences of this are …    │ │ B  It is mostly … │ │
│    │                                       │ ...                   │
│    │ 03  America is stuck in a debate …    │ ┌ ● 回答正确  定位原文 ┐ │
│    │                                       │ │ 解析……             │ │
│    │ [参考译文] [重点词汇] [长难句]            │ [参考译文]    [■ 下一题→]│
└────┴───────────────────────────────────────┴──────────────────────┘
       ↑原文：页面底色 --bg，serif 17.5px          ↑答题区：宽 440px
```

- **顶栏** `.ws-topbar`：高 60px、`--surface` 白底、底部 1px `--border`。
  - 返回按钮只放图标；`.ws-title` 15px/600。
  - **本来就是“多选一”的切换**（题型、Passage）改成**分段控件**：外层 `--surface-subtle` 底、圆角 10px、内边距 3px；每项 13px `--ink-secondary`；选中项白底 + `--shadow-sm` + 600 字重。只改样式，点击逻辑不变。
  - “考试模式”“切回学习模式”在现有代码里是**两个独立按钮**（会弹确认、开始计时），**不要改成分段控件**，保持按钮形式，用 `.btn .btn-sm`（计时中需要醒目时用 `.btn-danger`），按钮文字不改。上面线框图里的“[学习|考试]”只是示意位置。
  - **考试计时** `.exam-clock`：`--font-num` 16px，前面一个时钟图标；`.urgent` 时文字 `--red`。类名保留。
- **左栏原文**（`ArticleViewer.vue` 的 `.article-pane`）：
  - 背景 `--bg`（和页面同色，像一张纸），右侧 1px `--border`。去掉卡片边框和阴影（`.dual-pane` 不再是白色卡片，改成无边框的两栏网格）。
  - 段落：左侧 34px 宽的段号列（`--font-num` 13px `--muted`），正文 `--font-serif`，字号继续用现有的 `--para-size` 变量（定义在 `ArticleViewer.vue`，三档：`fs-sm` / 默认 / `fs-lg`，现在是 15 / 16.5 / 18.5px，**改为 15.5 / 17.5 / 19px**），行高 1.78，颜色 `#2A2925`（可以新增变量 `--ink-reading`）。段间距 18px。
  - **原文依据** `mark.evidence-mark`（**类名保留**）：`background: var(--marker-soft); box-shadow: inset 0 -2px 0 var(--marker); border-radius: 2px; box-decoration-break: clone;`
  - 可点查的单词 `.w-tok`（**类名保留**）：默认无样式；悬停时 1.5px 墨色点状下划线。
  - 原文里的中文注释（如“(音节)”）：12px sans `--muted`。
  - 底部 `.aux-bar`（参考译文 / 重点词汇 / 长难句）：改为分段控件或 `.btn-ghost` 文字按钮。`.aux-view` 里的中文译文用 sans 15px 行高 1.8。
- **右栏答题**（`.quiz-pane`）：宽 440px、背景 `--bg`、内边距 `24px 30px`。
  - 题号导航 `.q-nav`：38×32、圆角 8px、`--font-num` 14px、白底 1px `--border-strong`；当前题墨色底白字；已答对的题下方 5px `--green` 圆点，答错的 `--red` 圆点。
  - 题干 `.q-stem`：serif 19px / 行高 1.5，上方可加 12px `--muted` 小字“第 51 题”。（选词填空时 `lang="zh-CN"`，题干用 sans。）
  - **选项** `.opt-btn`（**类名保留**）：整行按钮，内边距 `12px 14px`、圆角 11px、白底、1px `--border`，间距 8px。`.opt-letter` 为 26px 圆形、1px `--border-strong` 边框、12.5px/600。`.opt-text` serif 15.5px。
    - 悬停：边框 `--border-strong`。选中未提交：边框 `--ink`、字母圈墨色底白字。
    - 正确：底 `--green-soft`、边框 `--green-border`、字母圈 `--green` 实心白字。错误：同理用 red。`.opt-mark` 图标颜色用 `--green / --red`。
  - 选词填空 `.wordbank-grid`、段落匹配 `.match-grid`：词块 / 字母块使用和选项相同的边框、圆角、选中、对错规则；英文词用 serif。
  - **解析** `.analysis-box`（**类名保留**）：白底、1px `--border`、圆角 12px、内边距 `16px 18px`。头部：8px 语义色圆点 + “回答正确 / 回答错误” 600 + 右侧“定位原文”文字按钮（12.5px、底部 1px 下划线，**按钮文字保留“定位原文”**）。正文 13.5px / 行高 1.65 `--ink-secondary`。
  - `.distractor-list`（**类名保留**）：每个干扰项一行，左边字母（serif），行间 1px `--border`。
  - 底部操作栏：左“参考译文”`.btn-ghost`，右主按钮 `btn-primary`（如“提交本题”“下一题 →”，**现有按钮文字全部不改**）。
- **查词浮层** `.word-popover`（**类名保留**）：墨色底 `--ink`、文字 `#F5F3EE`、圆角 10px、宽 230–260px、`--shadow-float`。单词 serif 17px、音标 serif `#B9B3A7`、释义 12.5px；“加入生词本”操作用 `--marker` 色文字。关闭按钮浅色。
- **套卷总览**（`view = 'papers'`）：按年份分组，年份标题用 serif 20px。每套一行 `.paper-row`（**类名保留，数量必须仍是 18**）：左边“2023 年 6 月 · 第 1 套”15px/600，中间三个题型进度（小字 + 细进度条），右边按钮。行间 1px `--border`，不要每行一个卡片。
- **错题本**（`view = 'mistakes'`）：同样的列表行样式；`.mistake-meta` 里的错因用 `.badge-red`；“重练”按钮 `btn-primary btn-sm`。
- **考试成绩 / 结果页**：分数用 `--font-num` 48px，各题型正确率用细进度条（`--ink`），错题列表沿用上面的列表样式。“考试成绩”这几个字保留。

### 4.5 统计与设置 —— `StatsSettingsView.vue`

- 顶部标签 `.seg-tabs`：与 §4.3 相同的下划线式文字标签。**按钮文字“复盘统计”“计划与存档”保留。**
- KPI 卡 `.kpi-card`：4 列，卡内小字标签（12.5px `--muted`）+ `--font-num` 32px 数字 + 一行辅助说明。不要彩色图标块。
- **“词汇掌握分布”标题保留**。`.stack-bar` 高 8px，段颜色：已掌握 `--green`、学习中 `--marker-strong`、待复习 `--amber`、未学 `--surface-subtle`（按现有 `vocabDistList` 的键对应，去掉写死的颜色）。图例同首页。
- 分题型正确率 `.kind-row`：名称 + 右侧百分比（`--font-num`）+ 6px 墨色进度条。
- 弱项 `.weak-item`：左侧 3px `--amber` 竖条 + 文字，不要彩色背景框。
- 最近交卷表格 `.table-wrap`：表头 12px `--muted` 500，行间 1px `--border`，数字列右对齐 `--font-num`。
- 设置表单 `.form-grid`：标签 13px `--ink-secondary`，输入框统一 `.input`。
- 数据操作区：普通按钮 `.btn`；“重置”用 `.btn-danger`。`.inline-confirm` 改为白底 + 1px `--border` + 左侧 3px 竖条（`.danger` 时竖条为 `--red`）。**按钮文字“导出 JSON 备份”等全部保留。**

### 4.6 空状态、加载、错误

- 空状态：居中，40px 的线条图标（`--border-strong`），一句 15px/600 标题 + 一句 13px `--muted` 说明 + 一个按钮。不要插画。
- 加载：文字 + 可选的 3 个点的淡入淡出动画，颜色 `--muted`。
- 错误卡：白底 + 1px `--red-border`，图标 `--red`。

---

## 5. 动效

- 只用 `transition`，时长 0.15–0.2s，`ease`。
- 允许：按钮按下 `translateY(1px)`、悬停换底色、浮层淡入 + 上移 4px、进度条宽度过渡 0.25s。
- 不要：弹跳、缩放、旋转动画、页面切换大动画、骨架屏闪烁。
- 加上 `@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }`。

---

## 6. 测试锚点（必须原样保留）

`tests/browser_smoke.cjs`（CI 会跑）依赖以下内容。改模板时**逐条核对**：

| 类型 | 必须保留的内容 | 所在位置 |
| --- | --- | --- |
| 标题 | 角色为 heading、名称含“今日学习” | HomeView |
| 按钮文字 | 匹配 `/开始今日背词\|继续今日背词/` | HomeView |
| 类名 | `.headword` | VocabRecall |
| 文本 | “已评定：认识”（即 `已评定：{{label}}`） | VocabRecall |
| 类名 | `.rating-row` | VocabRecall |
| 类名 | `.nav-list`，且其中有文字“真题阅读”“统计与设置” | App |
| 类名 | `.opt-btn` | ReadingView |
| 按钮文字 | “提交本题” | ReadingView |
| 类名 | `.analysis-box`、`.distractor-list` | ReadingView |
| 按钮文字 | 含“定位原文” | ReadingView |
| 选择器 | `mark.evidence-mark`（标签必须是 `<mark>`） | ArticleViewer |
| 类名 | `.w-tok`、`.word-popover` | ArticleViewer / WordPopover |
| 按钮文字 | 含“套卷总览”、含“返回当前精读”、含“考试模式” | ReadingView |
| 类名 | `.paper-row`（共 18 个） | ReadingView |
| 按钮文字 | “立即开始”、“交卷评分”、“确认交卷” | ReadingView |
| 类名 | `.exam-clock` | ReadingView |
| 文本 | 含“考试成绩” | ReadingView |
| 文本 | “词汇掌握分布” | StatsSettingsView |
| 按钮文字 | “计划与存档”、含“导出 JSON 备份” | StatsSettingsView |

另外：README 里列出的背词快捷键（1/2/3、H、Space/Enter、R/Shift+R、S、X、Z）全部要能用。

---

## 7. 执行步骤与验收

**每一步只改该步列出的文件。** 做完一步：跑验证 → 截图 → 给用户看 → 用户同意 → 下一步。

| 步骤 | 内容 | 允许修改的文件 | 验收标准 |
| --- | --- | --- | --- |
| 1 | 设计令牌 + 全局组件 | `frontend/src/style.css` | 全站变成暖纸 + 墨色，没有蓝色和渐变；各页面功能不变 |
| 2 | 外壳与侧栏 | `App.vue` | 符合 §4.1；侧栏可收起；`.nav-list` 在 |
| 3 | 首页 | `HomeView.vue`（如需格式化日期的小工具函数，可加到 `utils/text.js`，并在 `frontend/tests` 补单测） | 符合 §4.2；所有数字来自接口；不存在的字段不显示 |
| 4 | 背词 | `VocabView.vue`、`VocabRecall.vue`、`WordLibrary.vue`、`PronounceButton.vue` | 符合 §4.3；全部快捷键可用；回忆态与详情态都截图 |
| 5 | 阅读 | `ReadingView.vue`、`ArticleViewer.vue`、`WordPopover.vue` | 符合 §4.4；选词填空、段落匹配、仔细阅读、考试模式、错题重练、套卷总览都截图 |
| 6 | 统计与设置 | `StatsSettingsView.vue` | 符合 §4.5 |
| 7 | 收尾 | 以上文件内的遗留写死颜色；`frontend/README.md`（如有说明需要更新） | 组件里搜不到写死的旧蓝色（`#3b5bdb`、`#4c6ef5`、`#eef2ff`、`#e0e7ff` 等）；三种窗口尺寸截图通过 |

**每步都要跑的验证命令**（在项目根目录 `D:\deepseek_harness\CET6Coach`）：

```powershell
npm --prefix frontend test          # 前端单测
npm --prefix frontend run build     # 构建必须成功
node tests/browser_smoke.cjs        # 浏览器冒烟测试（流程与 CI 相同；运行前提见该脚本开头与 .github/workflows/ci.yml）
python -B -m unittest discover -s tests -v   # 后端测试（虽然不改后端，也要确认没被波及）
```

**截图检查尺寸**：1366×768、1920×1080，以及 Windows 显示缩放 150%。重点看：文字有没有被截断、两栏有没有挤压、单词卡在小屏能否不出滚动条。

**禁止**：为了让测试通过而修改测试文件；跳过验证说“应该没问题”；一次性改完所有页面再验证。

---

## 8. 交付前自检清单

- [ ] `style.css` 的 `:root` 已整体替换，旧变量名全部仍然存在
- [ ] 组件里没有写死的旧蓝色 / 渐变（`linear-gradient` 只允许出现在 `.hl` 荧光笔和背词遮挡框的斜纹里）
- [ ] 英文内容（`lang="en"`）全部是衬线体；大号数字全部是 `--font-num`
- [ ] 黄色只出现在：单词高亮、原文依据、“今日新词 / 学习中”小面积色块、侧栏今天的小横条、品牌标识下划线、已收藏的星形
- [ ] 首页没有装饰 SVG；没有编造的数据
- [ ] §6 的测试锚点逐条核对过
- [ ] 四条验证命令全部通过，并附上实际终端输出
- [ ] 1366×768 / 1920×1080 / 150% 缩放截图已给用户确认
- [ ] 没有改动 `<script>` 逻辑、后端、依赖、测试文件
