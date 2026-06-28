# Intelligent Customer Service

电商智能客服 Agent 的前后端一体化演示工程，当前覆盖：

- 知识库管理与发布
- 混合检索与引用返回
- Agent runtime / trace / handoff / feedback
- 企业级 demo 数据与演示脚本

核心设计与路线图见：

- `docs/design/ecommerce-agent-architecture.md`
- `docs/roadmap/ecommerce-agent-harness-first-llm-plan.md`

## 快速启动

### 本地开发

1. `cp .env.example .env`
2. `npm run bootstrap:server`
3. `cd web && npm install`
4. `npm run db:up`
5. `npm run migrate`
6. `npm run seed:auth`
7. `npm run seed:demo`
8. `npm run dev:server`
9. `npm run dev:web`

说明：

- 后端统一使用项目根目录的 `.venv`
- 不要在 `server/` 子目录再创建或使用第二套 `server/.venv`
- 如果需要手动执行后端命令，请优先使用 `./.venv/bin/python ...`

默认地址：

- Web: `http://127.0.0.1:3001`
- API: `http://127.0.0.1:8000`
- PostgreSQL: `localhost:54329`

Demo 账号：

- `admin@demo.local`
- `Admin@123456`

### 配置 GLM 5.2

项目已经支持通过 OpenAI-compatible 方式接入智谱 GLM 5.2。

1. `cp .env.example .env`
2. 在 `.env` 中填写 `LLM_API_KEY`
3. 保持以下配置：

```bash
LLM_DEFAULT_BACKEND=glm
LLM_DEFAULT_MODEL=glm-5.2
LLM_BASE_URL=https://open.bigmodel.cn/api/coding/paas/v4/
LLM_ROUTER_ENABLED=true
LLM_RESPONSE_ENABLED=true
MODEL_ROUTE_PROVIDER=glm
MODEL_ROUTE_ECONOMY_MODEL=glm-5.2
MODEL_ROUTE_BALANCED_MODEL=glm-5.2
MODEL_ROUTE_PREMIUM_MODEL=glm-5.2
```

如果暂时不想启用模型增强，可把 `LLM_ROUTER_ENABLED` 或 `LLM_RESPONSE_ENABLED` 改为 `false`。

### Docker Compose

一条命令启动前端、后端和 PostgreSQL + pgvector：

```bash
docker compose up --build
```

如果本机 `3001` 或 `8000` 已被占用，可覆盖端口后再启动：

```bash
WEB_PORT=3001 API_PORT=8001 docker compose up --build
```

Compose 默认会在 API 容器启动时自动执行：

- `alembic upgrade head`
- `bootstrap_enterprise_demo.py`
- `seed_demo_knowledge.py`

启动后访问：

- Web: `http://localhost:3001`
- API Health: `http://localhost:8000/api/health`

常用命令：

```bash
docker compose down
docker compose logs -f api
docker compose logs -f web
docker compose logs -f db
```
