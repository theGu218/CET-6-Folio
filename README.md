<div align="center">

# CET-6 Folio

**「纸 · 墨 · 荧光笔」—— 纯本地的大学英语六级背词与真题精读桌面软件**

[![CI](https://github.com/theGu218/CET-6-Folio/actions/workflows/ci.yml/badge.svg)](https://github.com/theGu218/CET-6-Folio/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/theGu218/CET-6-Folio?color=1D1C1A)](https://github.com/theGu218/CET-6-Folio/releases)
[![License: GPL-2.0](https://img.shields.io/badge/License-GPL--2.0-4E7A5B.svg)](LICENSE)

*Windows 本地运行 · 无需登录 · 题库与进度完全保存在本机 · FastAPI + Vue 3*

</div>

![CET-6 Folio 今日学习首页](docs/screenshots/home.png)

---

## 为什么做 CET-6 Folio

市面上的背词与刷题软件往往把“记单词”和“做真题”割裂开来，且充斥打卡弹窗与视觉噪音。**CET-6 Folio** 采用克制的「纸 · 墨 · 荧光笔」排版设计（暖纸底色、墨色字阶、Georgia 英文衬线体、仅在真正重点处使用的荧光黄），让六级核心词与 2023–2025 年真实阅读真题在一个安静的本地书桌上彼此联动。

## 核心体验

### 1. 核心背词：两段渐进回忆 + 真题荧光笔语境
- 内置 **2163** 个六级核心词，其中 **1035** 个词已绑定近三年（2023–2025）六级真题原句与真实考频；
- **先回忆，后核对**：默认遮挡中文释义，支持按 `H` 先看一句真题语境提示，评定后展开完整释义与全部真题出处（点击出处可直跳对应真题精读）；
- 改进 SM-2 间隔复习 + 本轮错词/模糊词小循环强化 + 自动英语朗读 + 全键盘快捷键（`1/2/3`、`H`、`Space`、`R`、`S`、`X`、`Z` 单步撤销）；
- 完整词库检索（支持词形还原）、生词本、错词本、已斩词管理，支持按真题考频优先学新词。

![核心背词：纸墨居中卡片与荧光笔高亮真题例句](docs/screenshots/vocab.png)

### 2. 真题阅读：暖纸双栏精读 + 深墨悬浮查词
- 收录 2023–2025 年 **18 套六级真题**（共 **540 题**，覆盖选词填空、段落匹配、仔细阅读），全部配备核对版逐题解析与完整 A/B/C/D 干扰项拆解；
- 进入阅读自动收起侧边栏，左文右题独立滚动；点击解析中的 **「定位原文」** 自动平滑滚至证据句并用荧光黄标出；
- **词读联动**：文章正文自由划词复制，单击任意英文单词即刻弹出深墨悬浮查词卡，查看音标释义、朗读并一键加入生词本，支持浅标文中未掌握核心词；
- 内置计时考试模式、断点续答、套卷总览与带完整原文的错题重练。

![真题阅读：暖纸双栏、荧光笔原文定位与深墨悬浮查词卡](docs/screenshots/reading.png)

### 3. 复盘统计与本地存档
- 词汇 5 态掌握分布条、分题型正确率、错因诊断建议与最近交卷记录；
- 支持一键导出 / 恢复 JSON 备份、导入自定义单词 CSV、重置前自动留存备份；
- 原 `CET-6 Coach` 老用户升级新版时，会自动无损继承原有 3.x 学习进度（2.x 老存档亦可在首页一键迁入）。

![复盘统计：五态词汇掌握分布、分题型正确率与错因诊断](docs/screenshots/stats.png)

---

## 开始使用（无需配置环境）

1. 前往 [Releases](https://github.com/theGu218/CET-6-Folio/releases) 下载最新的 Windows x64 便携包（`.zip`），完整解压到一个新目录。
2. 双击目录内的 `CET6Folio-portable\CET6Folio.exe`（早期 `v3.1.0` 压缩包内为 `CET6Coach.exe`，请保持与 `_internal` 文件夹同目录），无需安装 Python 或 Node.js。
3. 程序仅监听本机随机端口，自动以 Edge / Chrome 独立应用窗口打开；关闭全部学习窗口约 10 秒后后台服务自动退出。

> 存档默认保存在 `%APPDATA%\CET6Folio\v3\progress.json`；若在程序同级放入 `data\progress.json` 将自动启用便携模式。

---

## 源码开发、测试与打包

环境要求：Python 3.10+、Node.js 20+（推荐 24）。

```powershell
# 1. 安装后端依赖与前端依赖
python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci

# 2. 运行后端单元测试与前端测试
python -B -m unittest discover -s tests
npm.cmd --prefix frontend test

# 3. 构建前端静态资源并直接运行桌面窗口
npm.cmd --prefix frontend run build
python -B main.py

# 4. 打包 Windows 便携版 ZIP（输出至 dist/v3/）并解压自检
.\build.bat
python -B tests/check_package.py
```

---

## 更多文档与许可

- [前端开发说明与背词快捷键](frontend/README.md)
- [版本更新记录](CHANGELOG.md)
- [题库来源与免责声明](THIRD_PARTY.md)

项目代码按 [GPL-2.0](LICENSE) 许可开源。真题著作权归原权利人所有，解析由本项目整理，仅供个人学习参考。
