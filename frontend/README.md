# CET-6 Coach 本地联调

当前入口用于检查 Vue 3 与 FastAPI 的连接。它读取内置词库和真题，使用独立的临时存档。原桌面程序仍由 `python main.py` 启动。

## 检查构建后的页面

在仓库根目录运行以下命令。联调使用的 Python 依赖版本见 [requirements.txt](../requirements.txt)，本机验证环境为 Python 3.14 和 Node.js 24。

```powershell
npm.cmd --prefix frontend ci --ignore-scripts
npm.cmd --prefix frontend run build
python -m api
```

首次安装依赖或依赖锁文件更新时执行第一行。打开 [本地连接检查](http://127.0.0.1:8765/)，可核对词库数量、真题套数和存档版本。按 Ctrl+C 关闭服务。构建产物由 Python 提供，不需要同时启动 Vite。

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
- 如果页面提示缺少构建产物，完成构建后重启 Python 服务。
