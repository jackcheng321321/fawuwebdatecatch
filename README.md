# fawuwebdatecatch

一个面向法务/合规信息监控场景的后端服务。项目基于 `FastAPI + APScheduler + SQLite + Jina Reader + Playwright + DeepSeek + 飞书机器人` 实现，目标是把“站点监控、内容筛选、AI 分析、消息推送、运行留痕”串成一条可部署、可排查、可维护的流水线。

## 当前项目实现的功能效果

- 从 `data/site_configs.xlsx` 的 `sites` 工作表读取站点监控配置。
- 支持每日定时执行，也支持通过 Swagger 或接口手动触发运行。
- 列表页抓取优先走 `Jina Reader`，如果结构化结果不完整或失败，再回退到 `Playwright` 浏览器抓取。
- 只保留“当天发布且标题命中关键词”的候选内容，避免推送历史噪音。
- 详情页正文交给 `DeepSeek` 做相关性评分、等级判断、摘要和命中理由输出。
- 将命中结果通过飞书自定义机器人发送为 `JSON 2.0` 卡片消息。
- 使用 `SQLite` 保存运行记录、抓取结果、推送去重记录，方便回查。
- 通过控制台日志、文件日志和 `artifacts` 失败快照保留排障信息。
- 提供 Swagger 文档入口 `/docs`，便于调试和验收。

## 技术结构

### 1. 服务入口

- `src/fawu_monitor/main.py`
  - 负责组装配置、数据库、抓取客户端、AI 客户端、飞书通知器、调度器。
  - 启动时加载 Excel 配置、初始化 Playwright、启动定时任务。

### 2. 接口层

- `src/fawu_monitor/api.py`
  - 提供健康检查、配置预览、配置重载、手动触发全量运行、单站点调试运行、按 `run_id` 查询结果等接口。

### 3. 配置层

- `src/fawu_monitor/settings.py`
  - 从 `.env` 读取环境变量。
  - 自动创建 `data`、`logs`、`storage`、`artifacts` 目录。
- `src/fawu_monitor/config_service.py`
  - 读取 `data/site_configs.xlsx`。
  - 首次运行如果没有 Excel，会自动生成模板。
  - 校验必填列并解析站点配置。

### 4. 核心业务层

- `src/fawu_monitor/monitor_service.py`
  - 负责完整监控主流程：
  - 加载站点配置。
  - 抓取列表页。
  - 过滤当天内容。
  - 过滤标题关键词。
  - 抓取详情页。
  - 调用 DeepSeek 分析。
  - 写入 SQLite。
  - 去重后推送飞书。

### 5. 基础能力层

- `src/fawu_monitor/jina_client.py`
  - 封装 Jina Reader 请求。
- `src/fawu_monitor/browser_client.py`
  - 封装 Playwright 浏览器抓取。
- `src/fawu_monitor/deepseek_client.py`
  - 调用 DeepSeek 并解析 JSON 结果。
- `src/fawu_monitor/feishu_client.py`
  - 构建飞书卡片并发送消息。
- `src/fawu_monitor/database.py`
  - 初始化 SQLite 表结构并持久化运行数据。
- `src/fawu_monitor/logging_utils.py`
  - 输出控制台日志、`service.log`、`error.log`。
- `src/fawu_monitor/scheduler.py`
  - 配置每日定时执行任务。

## 目录结构

```text
fawuwebdatecatch/
├─ src/fawu_monitor/       # 服务主代码
├─ tests/                  # 单元测试
├─ data/                   # Excel 配置目录
├─ logs/                   # 运行日志目录
├─ storage/                # SQLite 数据目录
├─ artifacts/              # 抓取失败快照目录
├─ .env.example            # 环境变量模板
├─ Dockerfile              # 镜像构建文件
├─ docker-compose.yml      # Docker Compose 部署文件
└─ README.md               # 当前说明文档
```

## 环境变量说明

先复制环境变量模板：

```powershell
Copy-Item .env.example .env
```

建议至少确认下面这些变量：

| 变量名 | 是否必填 | 作用 |
| --- | --- | --- |
| `APP_PORT` | 否 | 服务端口，默认 `3010` |
| `APP_TIMEZONE` | 否 | 服务时区，默认 `Asia/Shanghai` |
| `SCHEDULE_HOUR` | 否 | 每日定时任务小时 |
| `SCHEDULE_MINUTE` | 否 | 每日定时任务分钟 |
| `DEEPSEEK_API_KEY` | 是 | DeepSeek 接口密钥 |
| `DEEPSEEK_MODEL` | 否 | 默认 `deepseek-chat` |
| `FEISHU_WEBHOOK_URL` | 是 | 飞书群机器人 webhook |
| `FEISHU_SIGN_SECRET` | 按需 | 飞书机器人签名密钥 |
| `FEISHU_REQUIRED_KEYWORD` | 按需 | 飞书卡片标题前缀关键词 |
| `JINA_API_KEY` | 按需 | Jina Reader 密钥，未配置也可尝试公开能力 |
| `FAWU_IMAGE` | 按需 | 远程镜像地址，默认 `fawuwebdatecatch:latest` |

`.env.example` 里已经给了完整模板，按实际情况填写即可。

## Excel 配置说明

服务运行时默认读取：

```text
data/site_configs.xlsx
```

仓库中另外提供了一个可提交的模板文件：

```text
data/site_configs.template.xlsx
```

建议你先复制模板，再填写真实站点信息：

```powershell
Copy-Item data\site_configs.template.xlsx data\site_configs.xlsx
```

如果运行时 `data/site_configs.xlsx` 不存在，程序也会自动创建模板文件，工作表固定为：

```text
sites
```

### 必填列

- `站点名称`
- `列表URL`
- `标题关键词`
- `内容关键词`

### 可选列

- `是否启用`
- `站点时区`
- `列表抓取方式`
- `列表等待选择器`
- `列表正文选择器`
- `详情抓取方式`
- `详情等待选择器`
- `详情正文选择器`

### 抓取方式支持值

- `auto`
- `jina`
- `browser`

## Docker 部署说明

### 1. 前置准备

你的机器需要先安装：

- Docker Desktop
- Docker Compose（Docker Desktop 已自带）

建议在项目目录下手工准备数据目录，避免第一次排查时看不到挂载内容：

```powershell
New-Item -ItemType Directory -Force data,logs,storage,artifacts
```

### 2. 配置环境变量

```powershell
Copy-Item .env.example .env
```

然后编辑 `.env`，至少填好：

- `DEEPSEEK_API_KEY`
- `FEISHU_WEBHOOK_URL`

如果你的飞书机器人启用了签名校验，还要填：

- `FEISHU_SIGN_SECRET`

### 3. 准备站点配置

```powershell
Copy-Item data\site_configs.template.xlsx data\site_configs.xlsx
```

然后编辑：

```text
data/site_configs.xlsx
```

### 4. 构建并启动容器

在项目根目录执行：

```powershell
docker compose up -d --build
```

这条命令会做三件事：

1. 根据 `Dockerfile` 构建镜像。
2. 挂载本地 `data`、`logs`、`storage`、`artifacts` 到容器内。
3. 以后台模式启动服务。

### 5. 验证部署是否成功

查看容器状态：

```powershell
docker compose ps
```

查看实时日志：

```powershell
docker compose logs -f fawuwebdatecatch
```

浏览器打开：

- Swagger 文档：[http://127.0.0.1:3010/docs](http://127.0.0.1:3010/docs)
- 健康检查：[http://127.0.0.1:3010/api/health](http://127.0.0.1:3010/api/health)

如果健康检查返回：

- `sites_loaded` 大于 `0`，说明 Excel 配置已正确加载。
- `config_issues` 为空，说明配置校验通过。

### 6. 首次部署后的实际操作顺序

建议你按这个顺序做，不要上来就直接怼定时任务：

1. 先启动服务。
2. 打开 `data/site_configs.xlsx`，填好需要监控的站点。
3. 访问 Swagger，先调 `GET /api/config/preview` 检查配置有没有被正确解析。
4. 再调 `POST /api/debug/site-run` 单站点调试。
5. 确认结果正常后，再让它跑定时任务或手动执行 `POST /api/runs/trigger`。

这一步我得提醒你一句：如果你连单站点调试都没过，就急着上生产定时跑，那不是部署，是给自己埋雷。

## Docker 常用命令

启动或重建：

```powershell
docker compose up -d --build
```

查看日志：

```powershell
docker compose logs -f fawuwebdatecatch
```

重启服务：

```powershell
docker compose restart fawuwebdatecatch
```

停止并删除容器：

```powershell
docker compose down
```

查看镜像：

```powershell
docker images
```

## 更新部署说明

### 方案一：本机源码重新构建

适合你直接在服务器或目标机器上拉代码部署。

```powershell
git pull
docker compose up -d --build
```

说明：

- `data`、`logs`、`storage`、`artifacts` 是本地挂载目录，不会因为容器重建而丢失。
- 如果你只改了 `.env` 或 Excel，也通常不需要重新构建镜像，直接重启即可。

只重启容器：

```powershell
docker compose restart fawuwebdatecatch
```

如果你修改的是下面这两类本地配置，也不应该推到公开仓库：

- `.env`
- `data/site_configs.xlsx`

### 方案二：使用 GHCR 镜像更新

项目已经带了 GitHub Actions 工作流：

```text
.github/workflows/docker-image.yml
```

当代码推送到 `main` 后，会自动构建并推送镜像到：

```text
ghcr.io/<你的 GitHub 用户名或组织名>/<仓库名>:latest
```

如果你希望部署机器直接拉远程镜像，先把 `.env` 里的 `FAWU_IMAGE` 改成真实地址，例如：

```env
FAWU_IMAGE=ghcr.io/example-org/fawuwebdatecatch:latest
```

然后执行：

```powershell
docker compose pull
docker compose up -d
```

## 日志、数据和排障说明

### 日志目录

- `logs/service.log`：正常运行日志
- `logs/error.log`：错误日志

日志格式里带有：

- `run_id`
- `site`

这两个字段很关键，出问题时你可以按一次运行或某个站点去定位。

### 数据目录

- `storage/monitor.db`
  - 保存运行记录、抓取条目、推送去重数据。

### 失败快照目录

- `artifacts/`
  - 当 Jina 抓取失败、结构化结果不完整、详情页正文异常时，会把原始内容或错误信息写进这里。

### 常见问题排查

- 健康检查里 `config_issues` 不为空：
  - 先检查 `site_configs.xlsx` 的列名是否完全匹配。
- 服务能运行但没有推送：
  - 先确认站点内容是不是“当天发布”。
  - 再确认标题关键词是否命中。
  - 再确认正文内容是否真的命中 `内容关键词`。
  - 最后检查 `FEISHU_WEBHOOK_URL` 和飞书签名配置。
- 定时任务没有按预期执行：
  - 检查 `.env` 里的 `APP_TIMEZONE`、`SCHEDULE_HOUR`、`SCHEDULE_MINUTE`。
- 某些页面抓不到：
  - 优先给对应站点配置 `等待选择器`、`正文选择器`。
  - 必要时把抓取方式固定成 `browser`。

## GitHub 构建说明

项目已经包含 GitHub Actions 镜像构建文件：

```text
.github/workflows/docker-image.yml
```

默认行为：

- 当代码推送到 `main` 时自动构建镜像。
- 自动推送到 `ghcr.io/<GitHub用户名或组织名>/<仓库名>:latest`。
- 不需要你单独配置 Docker Hub 密钥。

你真正需要自己填写的只有本地运行配置：

- `.env`
- `data/site_configs.xlsx`

这两个文件不要提交到公开仓库，否则你就是在公开自己的运行参数和监控目标。

## 常用接口

- `GET /api/health`
- `GET /api/config/preview`
- `POST /api/config/reload`
- `POST /api/runs/trigger`
- `POST /api/debug/site-run`
- `GET /api/runs/{run_id}`

## 本地开发与测试

如果你要在本机直接调试代码，而不是走 Docker，可以使用下面的命令：

安装依赖：

```powershell
python -m pip install -U pip
python -m pip install -e .[dev]
python -m playwright install chromium
```

运行测试：

```powershell
python -m pytest
```

直接启动服务：

```powershell
uvicorn fawu_monitor.main:app --host 0.0.0.0 --port 3010
```

## 部署建议

这个项目现在的设计重点不是“抓得多花”，而是“出了问题能顺着日志、数据库、快照快速定位”。所以你后续如果还要扩展，优先级应该是：

1. 先把 Excel 配置维护好。
2. 先用单站点调试跑通。
3. 先看日志和快照再怀疑代码。
4. 真要扩功能，再加，不要把简单监控系统硬搞成一坨过度抽象的怪物。
