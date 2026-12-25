# CET-6 Coach 3.1 · 六级冲刺

[![CI](https://github.com/theGu218/cet6-coach/actions/workflows/ci.yml/badge.svg)](https://github.com/theGu218/cet6-coach/actions/workflows/ci.yml)

Windows 本地六级背单词与真题阅读精读软件（FastAPI + Vue 3）。纯本地运行、无需登录、题库与学习进度全部保存在本机。

## 开始使用

1. 在 Releases 下载便携包 `CET6Coach-v3.1.0-windows-x64.zip`，完整解压到新目录。
2. 双击 `CET6Coach-portable\CET6Coach.exe`（保持与 `_internal` 同目录），无需安装 Python 或 Node.js。
3. 程序仅监听本机随机端口，自动通过 Edge/Chrome 独立应用窗口打开；关闭窗口约 10 秒后后台服务自动退出。

## 核心功能

- **今日学习**：考期倒计时与每日建议词量、到期复习与新词进度、真题续练入口、近 7 天学习时长柱状图；检测到旧版存档时支持一键迁入。
- **核心背词（墨墨式体验）**：
  - 内置 **2163** 个六级核心词，其中 **1035** 个词已绑定近三年（2023–2025）六级真题原句与真实考频；
  - 两段式渐进回忆（先回忆 → 可选真题语境提示 `H` → 评定后看完整释义与全部真题原句），点击原句出处可直跳对应真题精读；
  - 改进 SM-2 间隔复习 + 本轮错词/模糊词小循环强化 + 自动朗读（兼容 Edge 高质量自然英语语音）+ 全键盘快捷键（`1/2/3`、`Space`、`H`、`R`、`S`、`X`、`Z` 撤销）；
  - 完整词库检索（支持词形还原）、生词本、错词本、已斩词管理，支持按真题考频优先学新词。
- **真题阅读精读**：
  - 收录 2023–2025 年 **18 套六级真题**（共 540 题，覆盖选词填空、段落匹配、仔细阅读），全部配备核对版逐题解析与完整 A/B/C/D 干扰项拆解；
  - 左文右题独立滚动（支持一键收起侧边栏宽屏阅读）、选词填空词块点选填入、点击解析平滑滚动并荧光高亮原文、随时可重做本篇；
  - **词读联动**：文章正文自由划词复制，单击任意英文单词弹出轻量悬浮查词气泡并一键收藏，支持浅色标出文中未掌握的六级核心词；
  - 支持计时考试模式与带完整原文的错题重练。
- **复盘统计与本地存档**：
  - 词汇 5 态分布条、阅读分题型正确率、错因诊断建议与最近交卷记录；
  - 支持导出/恢复 JSON 备份（兼容旧版 `progress.json`）、导入自定义单词 CSV、重置前自动留存备份。

## 开发与打包

```powershell
# 后端单元测试与规范 REST API 测试
python -B -m unittest discover -s tests

# 前端测试与生产构建
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build

# 源码直接运行桌面窗体
python -B main.py

# 打包便携版 ZIP（输出至 dist/v3/）
.\build.bat
python -B tests/check_package.py
```

[前端说明与快捷键](frontend/README.md) · [更新记录](CHANGELOG.md) · [题库来源与免责声明](THIRD_PARTY.md)

项目代码按 [GPL-2.0](LICENSE) 发布。真题著作权归原权利人所有，解析由本项目整理，仅供个人学习参考。
