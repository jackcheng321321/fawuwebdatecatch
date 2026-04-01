2026-04-01 18:51:26 +08:00
- 具体修改的原因和目标：根据《需求概述.md》从空仓库实现一个可部署到本地 Docker 的站点监控服务，完成 Excel 配置读取、Jina 优先抓取、Playwright 回退、DeepSeek 分析、飞书卡片推送、SQLite 运行记录、Swagger 调试接口、每日定时任务、Docker 与 GitHub Actions 构建链路，并保证日志和失败快照可用于排障。
- 具体改了哪些文件的哪些模块的代码：
- `pyproject.toml`：新增 Python 项目配置、运行依赖、测试依赖和 pytest 配置。
- `README.md`：新增项目说明、本地安装、Docker 使用、接口说明和测试指令。
- `.env.example`：新增服务运行所需环境变量模板。
- `.gitignore`、`.dockerignore`：新增 Python、运行数据、日志和构建输出忽略规则。
- `Dockerfile`、`docker-compose.yml`：新增本地 Docker 部署配置，包含 Playwright Chromium 安装和数据卷挂载。
- `.github/workflows/docker-image.yml`：新增 GHCR 镜像构建与推送工作流。
- `src/fawu_monitor/settings.py`：新增环境变量加载、路径解析和目录初始化逻辑。
- `src/fawu_monitor/models.py`：新增站点配置、抓取内容、候选项、AI 结果、运行摘要等核心模型。
- `src/fawu_monitor/logging_utils.py`：新增控制台与文件日志配置，统一输出 run_id 和 site 上下文。
- `src/fawu_monitor/config_service.py`：新增 Excel 模板生成、工作表读取、中文列校验、站点配置解析和关键词拆分逻辑。
- `src/fawu_monitor/database.py`：新增 SQLite 初始化、运行记录、抓取记录、推送去重记录的持久化逻辑。
- `src/fawu_monitor/extraction.py`：新增发布时间解析、标题关键词匹配、Jina 结构化结果解析、Markdown/HTML 候选项提取、完整率计算与去重逻辑。
- `src/fawu_monitor/jina_client.py`：新增 Jina Reader 请求封装、结构化提取请求头、文本结果解析逻辑。
- `src/fawu_monitor/browser_client.py`：新增 Playwright 浏览器抓取封装、等待选择器、正文选择器和基础发布时间探测逻辑。
- `src/fawu_monitor/deepseek_client.py`：新增 DeepSeek Chat Completion 调用、JSON 输出解析和失败重试逻辑。
- `src/fawu_monitor/feishu_client.py`：新增飞书自定义机器人签名计算、JSON 2.0 表格卡片构建、分页拆卡和推送逻辑。
- `src/fawu_monitor/monitor_service.py`：新增全量运行、单站点调试运行、Jina 到浏览器回退、时间过滤、标题过滤、详情分析、失败快照、推送去重与结果汇总主流程。
- `src/fawu_monitor/api.py`：新增健康检查、配置预览、配置重载、手动触发、单站点调试和运行详情查询接口。
- `src/fawu_monitor/scheduler.py`：新增 APScheduler 每日定时任务封装和下次执行时间查询。
- `src/fawu_monitor/main.py`：新增 FastAPI 应用入口、生命周期管理、依赖组装和路由注册。
- `tests/test_config_service.py`：新增 Excel 配置校验和有效配置加载测试。
- `tests/test_extraction.py`：新增发布时间解析、Markdown 候选项提取、关键词与当天过滤测试。
- `tests/test_monitor_service.py`：新增核心流程集成级单元测试，覆盖抓取、分析、持久化和推送主链路。

2026-04-01 18:58:30 +08:00
- 具体修改的原因和目标：补齐交付后的易踩坑项，避免 `docker compose` 使用占位镜像名时直接失败，并让本地构建运行与 GHCR 镜像部署两种方式都可共用一份配置。
- 具体改了哪些文件的哪些模块的代码：
- `docker-compose.yml`：将固定镜像名改为 `FAWU_IMAGE` 环境变量覆盖形式，默认可直接本地构建运行。
- `.env.example`：新增 `FAWU_IMAGE` 变量示例，便于后续切换 GHCR 镜像地址。
- `README.md`：补充 GHCR 镜像部署时的 `FAWU_IMAGE` 配置说明。

2026-04-01 19:19:48 +08:00
- 具体修改的原因和目标：项目已开发完成，补写面向交付和运维的正式说明文档，明确当前功能效果、技术结构、Docker 部署步骤、更新流程和排障入口，避免后续部署时只能看源码猜行为。
- 具体改了哪些文件的哪些模块的代码：
- `README.md`：重写项目说明文档，补充功能效果、技术结构、目录结构、环境变量、Excel 配置、Docker 部署、常用命令、更新部署、日志排障、接口说明和本地调试指令。

2026-04-01 19:34:00 +08:00
- 具体修改的原因和目标：准备将项目提交到公开 GitHub 仓库，同时补齐可交付的本地配置模板，并避免真实环境变量和真实站点监控表被误提交到公开仓库或误打进 Docker 镜像。
- 具体改了哪些文件的哪些模块的代码：
- `.gitignore`：将 `data/` 从整目录忽略改为仅忽略真实运行配置文件，允许提交 `data/site_configs.template.xlsx` 模板，同时继续忽略 `data/site_configs.xlsx`。
- `.dockerignore`：新增 `data/` 忽略规则，避免本地监控配置被打进 GitHub 构建出来的镜像。
- `README.md`：补充模板配置文件复制说明、GitHub 构建说明，以及公开仓库下 `.env` 和真实站点配置不应提交的提醒。
- `data/site_configs.template.xlsx`：新增可提交的 Excel 模板文件，供后续复制为真实配置使用。
- `.env`：基于 `.env.example` 新建本地环境变量文件，等待填写真实参数。
- `data/site_configs.xlsx`：基于模板新建本地实际站点配置文件，等待填写真实监控站点信息。

2026-04-01 20:00:39 +08:00
- 具体修改的原因和目标：修复 Excel 模板中文表头和示例内容显示为问号的问题，根因是通过 PowerShell 管道创建模板时发生字符丢失，需要重建模板文件以保证后续配置可读可填。
- 具体改了哪些文件的哪些模块的代码：
- `data/site_configs.template.xlsx`：重新生成模板文件，修复中文表头和示例数据乱码问题。
- `data/site_configs.xlsx`：重新生成本地实际配置文件，修复中文表头和示例数据乱码问题。

2026-04-01 20:26:24 +08:00
- 具体修改的原因和目标：排查基于 GHCR 镜像执行 `docker compose pull` 失败的问题，定位到本地 `.env` 中 `FAWU_IMAGE` 变量写成了重复赋值格式，导致 Compose 将整个 `FAWU_IMAGE=ghcr.io/...` 当成镜像名解析，从而触发 `invalid reference format`。
- 具体改了哪些文件的哪些模块的代码：
- `.env`：修正 `FAWU_IMAGE` 配置值，改为合法镜像地址 `ghcr.io/jackcheng321321/fawuwebdatecatch:latest`。

2026-04-01 20:43:24 +08:00
- 具体修改的原因和目标：修复 Docker 镜像环境下服务错误读取 `/usr/local/lib/python3.12/data/site_configs.xlsx` 的问题，根因是相对路径使用了包安装目录作为基准，导致容器没有读取挂载到 `/app/data` 的真实站点配置，从而单站点调试和配置预览都落到了镜像内的默认模板文件。
- 具体改了哪些文件的哪些模块的代码：
- `src/fawu_monitor/settings.py`：将相对路径解析基准从模块文件所在目录改为进程当前工作目录，保证本地开发和 Docker 容器都按实际启动目录解析 `data`、`logs`、`storage`、`artifacts` 等路径。
- `tests/test_settings.py`：新增相对路径解析回归测试，校验 `Settings` 在不同工作目录下会正确解析到当前项目目录而不是包安装目录。
