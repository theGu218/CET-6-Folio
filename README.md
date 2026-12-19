# CET-6 Coach 3.0 · 六级冲刺

[![CI](https://github.com/theGu218/cet6-coach/actions/workflows/ci.yml/badge.svg)](https://github.com/theGu218/cet6-coach/actions/workflows/ci.yml)

Windows x64 本地学习软件。围绕背词和真题阅读安排每日练习，无需登录，题库与进度保存在本机。

## 开始使用

1. 在 [v3.0.0 发布页](https://github.com/theGu218/cet6-coach/releases/tag/v3.0.0) 下载 `CET6Coach-v3.0.0-windows-x64.zip`，将整个压缩包解压到新目录。请保留旧版及其 data 文件夹。
2. 双击 `CET6Coach-portable\CET6Coach.exe`，让它和 `_internal` 目录放在一起。无需安装 Python 或 Node.js。
3. 进入「统计与设置」，选择考试日期和每日学习量。有旧版记录时，可先按下方说明恢复。
4. 关闭最后一个学习窗口后，后台服务约 10 秒自动退出。程序只监听本机的随机端口，优先使用 Edge 独立窗口，其次为 Chrome，再尝试默认浏览器。

## 学习功能

- **今日学习**　查看考期、复习任务和近七天学习时长。前台背词和阅读时按整分钟累计，连续两分钟无操作会暂停。
- **核心背词**　内置 2163 词。支持间隔复习、撤销、斩词、收藏、检索和真题例句。朗读依赖本机可用的英语语音。
- **真题阅读**　收录 2023–2025 年 18 套真题共 540 题。覆盖选词填空、段落匹配、仔细阅读，支持原文查词和错题重练。考试按篇计时，未答计错。退出不会暂停倒计时，超时后重新打开会自动结算。
- **统计与设置**　调整计划、查看词汇进度、阅读正确率和错因分布，导出或恢复 JSON 备份。

## 从旧版升级与备份

3.0 默认使用 `%APPDATA%\CET6Coach\v3\progress.json`，与旧版存档分开。程序旁已有 `data\v3\progress.json` 或旧版 `data\progress.json` 时优先使用可写的便携目录，进度保存在 `data\v3\progress.json`。默认位置不可写时会尝试程序旁的 data 目录和用户主目录下的 CET6Coach 文件夹。

- 关闭其他学习窗口，先在「统计与设置」导出当前备份。点击「恢复备份」，选择旧版的 `%APPDATA%\CET6Coach\progress.json` 或旧程序目录里的 `data\progress.json`，确认后即可迁入。软件只读取选中的文件。
- 恢复会**替换当前进度**，不会合并两份记录。恢复和重置前都会在当前存档旁自动创建 `progress_before_import*.json` 或 `progress_before_reset*.json`。考试中需先交卷。
- 旧版自定义内容、作文、翻译和积累本记录随备份保留。3.0 的学习页面使用内置题库，查阅旧模块请保留 [v2.1.4](https://github.com/theGu218/cet6-coach/releases/tag/v2.1.4)。旧版没有逐题记录的成绩无法还原为新版的逐题进度。

## 开发与验收

在 Windows 的项目根目录执行。当前构建使用 Python 3.14、Node.js 24 和 PyInstaller 6.22.0。

```powershell
python -m pip install -r requirements.txt pyinstaller==6.22.0
npm.cmd --prefix frontend ci --ignore-scripts
npm.cmd --prefix frontend run build
python -B main.py
```

```powershell
python -B -m unittest discover -s tests
npm.cmd --prefix frontend test
.\build.bat
python -B tests/check_package.py
```

便携包输出至 `dist/v3/`。构建从临时目录制包，旧版成品和个人存档不会被打包。每次分支推送或拉取请求会触发 [CI](https://github.com/theGu218/cet6-coach/actions/workflows/ci.yml)，自动检查代码、运行测试、构建 Windows ZIP、验证 EXE 重启及 Chrome 学习流程。CI 不自动发布版本。

[前端说明和快捷键](frontend/README.md) · [更新记录](CHANGELOG.md) · [题库来源与免责声明](THIRD_PARTY.md)

项目代码按 [GPL-2.0](LICENSE) 发布，内容数据另见来源说明。真题著作权归原权利人所有，解析由本项目整理，仅供个人学习参考。
