# AI Content Agent

个人 IP 短视频内容生产助手，基于 LangGraph 的可扩展 AI Agent 工作流。

## 功能清单（MVP）

| 功能 | 状态 |
|------|------|
| 选题生成（Topic Agent） | ✅ Mock / LLM 双模式 |
| 口播文案生成 30s/60s/3min | ✅ Mock / LLM 双模式 |
| 封面标题方案生成（Cover Agent） | ✅ Mock / LLM 双模式 |
| 视频上传 | ✅ |
| 语音转文字（Whisper） | ✅ Mock / 真实 Whisper 双模式 |
| 视频质量分析（Review Agent） | ✅ ffprobe + Mock 评分 |
| 数据分析页面 | ✅ 内容记录 + 汇总分析 |
| LangGraph 工作流 | ✅ 可扩展 |
| LLM 多 Provider 切换 | ✅ OpenAI / Anthropic / Qwen / Mock |
| React Dashboard（5 页） | ✅ |

---

## 快速启动

### 方式一：Docker Compose（推荐）

```bash
cp .env.example .env
docker compose up --build
```

访问：
- 前端：http://localhost:3000
- 后端 API：http://localhost:8000
- API 文档：http://localhost:8000/docs

### 方式二：本地开发

**后端**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # 编辑 .env 填写 DATABASE_URL 等
uvicorn app.main:app --reload --port 8000
```

**前端**

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

> 前端 dev 模式已配置 proxy，所有 `/api` 请求自动转发到 `localhost:8000`。

---

## 接入真实 LLM

1. 在 `.env` 中修改：
   ```
   LLM_PROVIDER=openai     # openai | anthropic | qwen
   LLM_MODEL=gpt-4o
   LLM_API_KEY=sk-...
   ```
2. 在 `backend/requirements.txt` 中取消注释 `openai` 或 `anthropic`
3. 重启后端，所有 Agent 自动切换到真实 LLM

---

## 接入 Whisper ASR

```bash
pip install openai-whisper
# 系统需要安装 ffmpeg
```

在 `.env` 中：
```
WHISPER_ENABLED=true
WHISPER_MODEL=base   # tiny / base / small / medium / large
```

---

## 项目结构

```
ai-content-agent/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI 路由
│   │   │   ├── topic.py
│   │   │   ├── script.py
│   │   │   ├── video.py
│   │   │   ├── analytics.py
│   │   │   └── cover.py
│   │   ├── agents/         # LangGraph Agents
│   │   │   ├── topic_agent.py
│   │   │   ├── script_agent.py
│   │   │   ├── review_agent.py
│   │   │   ├── cover_agent.py
│   │   │   └── workflow.py
│   │   ├── services/
│   │   │   ├── llm_service.py      # 统一 LLM 抽象
│   │   │   ├── whisper_service.py  # ASR 服务
│   │   │   ├── topic_service.py
│   │   │   ├── script_service.py
│   │   │   ├── video_service.py
│   │   │   ├── content_service.py
│   │   │   └── cover_service.py
│   │   ├── models/         # SQLAlchemy ORM
│   │   ├── schemas/        # Pydantic 数据校验
│   │   ├── database/       # 连接 & Session
│   │   ├── config/         # Settings + 账号画像
│   │   └── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/          # Dashboard / Topics / Scripts / Videos / Analytics
│   │   ├── components/     # Layout / ScoreRing / CopyButton / Spinner
│   │   ├── api/            # axios 封装
│   │   ├── router/         # React Router
│   │   └── types/          # TypeScript 类型
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## API 接口

| Method | Path | 说明 |
|--------|------|------|
| GET | `/api/topics` | 获取选题列表 |
| POST | `/api/topics/generate` | 生成选题 |
| PATCH | `/api/topics/{id}` | 更新选题状态 |
| POST | `/api/scripts/generate` | 生成口播文案 |
| GET | `/api/scripts/by-topic/{id}` | 获取选题文案 |
| POST | `/api/videos/upload` | 上传视频 |
| POST | `/api/videos/review/{id}` | 分析视频质量 |
| POST | `/api/videos/transcribe/{id}` | 触发语音转文字 |
| POST | `/api/covers/generate` | 生成封面标题方案 |
| GET | `/api/analytics/summary` | 数据汇总 |
| GET | `/api/analytics/contents` | 内容记录列表 |
| GET | `/health` | 服务状态 |

---

## 未来扩展路径

- [ ] 数字人视频生成（Phase 3）
- [ ] 自动视频剪辑建议（Phase 3）
- [ ] 抖音 / 视频号数据回流分析（Phase 4）
- [ ] 自动定时发布（Phase 4）
- [ ] 多账号管理（Phase 5）
