# CET-6 Coach · 靛蓝晨光本地预览

当前入口提供今日学习、核心背词、真题仔细阅读及基础统计。它读取内置词库和真题，使用独立的临时存档。刷新页面可继续本轮练习，关闭 Python 预览服务后记录清空。原桌面程序仍由 `python main.py` 启动。

## 检查构建后的页面

在仓库根目录运行以下命令。联调使用的 Python 依赖版本见 [requirements.txt](../requirements.txt)，本机验证环境为 Python 3.14 和 Node.js 24。

```powershell
npm.cmd --prefix frontend ci --ignore-scripts
npm.cmd --prefix frontend run build
python -m api
```

首次安装依赖或依赖锁文件更新时执行第一行。打开 [今日学习](http://127.0.0.1:8765/)，按 Ctrl+C 关闭服务。构建产物由 Python 提供，不需要同时启动 Vite。

## 体验 4.3

- 点击首页右上角设置考试日期。日期仅保留在当前标签页。背词和仔细阅读页面在前台获得焦点时累计时长，每满一分钟更新一次，刷新会丢弃未满一分钟的部分。
- 背词时按 H 展开例句、R 尝试用本机英语语音朗读、S 收藏。按 1 / 2 / 3 评为认识、模糊、忘记，查看释义后按空格或 Enter 继续。回忆时可按 X 跳过太简单的词，Z 撤销最近一次评分或跳过。重复练习会推迟本轮进度条前进。
- 仔细阅读可切换 18 套真题的 36 篇文章。点击选项立即判题，点击“定位原文”回看依据。切换到另一篇再返回，可查看已答题目的解析。解析由本项目整理，仅供参考。
- 当前只开放仔细阅读学习模式。其他题型、考试模式、完整词库管理、个人存档和新版桌面启动器尚未接入。统计与设置中保留本地连接检查。

## 修改前端

保持 `python -m api` 运行，另开一个终端，在仓库根目录运行 `npm.cmd --prefix frontend run dev`。打开 [开发页面](http://127.0.0.1:5173/)，开发服务器会把 `/api` 请求转发到 Python。后端默认端口是 8765，修改时请在两个终端设置相同的 `CET6COACH_PORT`。

## 验证

```powershell
python -B -m unittest discover -s tests
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

- `GET /api/health` 检查服务是否启动、存档版本和构建产物是否就绪。
- `GET /api/dashboard` 读取当天任务、词汇进度、阅读进度和近七天活动的摘要。
- 仅临时启动入口挂载 `/api/preview`，用于恢复或更新临时练习。通用应用默认不开放练习写入。
- 如果页面提示缺少构建产物，完成构建后重启 Python 服务。
