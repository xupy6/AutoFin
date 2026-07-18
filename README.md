# AutoFin Multi-Agent Intelligent Analysis Platform

技术驱动的 Multi-Agent 智能分析决策平台，面向金融、产业研究与企业经营分析场景，集成大模型调度、RAG 专业知识库、多智能体协同分析、图表渲染与 PPT/Word/Markdown 报告导出能力。

AutoFin is a Multi-Agent intelligent analysis and decision-support platform for finance, industry research, and business analysis. It combines unified LLM orchestration, RAG, agent collaboration, structured visualization, and report/PPT generation in one workflow.

## 核心能力 | Highlights

- 统一大模型调度与 Multi-Agent 协同  
  基于 LangChain 封装在线模型与本地模型，支持 DeepSeek、讯飞星火 PPT 能力，以及 Ollama 部署的 Qwen-2.5:7b。通过 LangGraph 构建动态调度流程，集成市场分析、财务分析、风险分析、战略分析、总结、报告、图表与 PPT 等 7+ 专业 Agent。

- Long/short-term memory  
  Short-term memory preserves the current conversation context, while long-term memory compresses key historical information for retrieval-augmented multi-round analysis.

- RAG 专业知识库  
  支持 PDF、Word、Markdown、TXT 等资料解析、切片、向量化和检索增强。系统采用 Top-K 筛选、相关性判断与上下文压缩机制，在生成前先判断检索内容是否有效，减少无效 token 输入并提升回答专业性。

- Multimodal output rendering  
  LLM outputs are normalized into structured content that can drive Chart.js-style chart specs, Mermaid diagrams, local PPT generation with `python-pptx`, and Markdown/Word report export.

- 工程化落地  
  提供 Flask + Socket.IO Web 交互界面，支持在线模式和离线 Ollama 模式，适合本地部署、私有化分析与轻量级演示。

## 技术栈 | Tech Stack

| Layer | Technologies |
| --- | --- |
| Agent Workflow | LangGraph, LangChain, Multi-Agent orchestration |
| LLM Providers | DeepSeek API, Xfyun Spark/PPT API, Ollama, Qwen-2.5 |
| RAG | ChromaDB, ONNX MiniLM embeddings, PDF/Word/TXT parsing |
| Backend | Python, Flask, Flask-SocketIO |
| Reports | Markdown, Word, python-pptx, Chart/Mermaid-style structured output |
| Frontend | HTML, CSS, JavaScript, realtime WebSocket updates |

## 项目结构 | Project Structure

```text
AutoFin/
├── ai_multiagent_system/
│   ├── agents/              # Specialized analysis agents
│   ├── core/                # Agent manager and workflow helpers
│   ├── llm/                 # LLM provider abstraction and prompts
│   ├── ppt/                 # Local and Xfyun PPT generation
│   ├── rag/                 # Document ingestion and vector retrieval
│   ├── ui/                  # Flask web application
│   ├── utils/               # Report conversion utilities
│   └── workflow/            # LangGraph nodes and graph builder
├── .env.example             # Environment variable template
├── .gitignore               # GitHub-safe ignore rules
└── README.md
```

## 快速开始 | Quick Start

```powershell
# 1. Install dependencies
pip install -r ai_multiagent_system/requirements.txt

# 2. Configure environment variables
copy .env.example .env

# PowerShell example:
$env:DEEPSEEK_API_KEY="your_deepseek_api_key"
$env:XFYUN_APP_ID="your_xfyun_app_id"
$env:XFYUN_API_SECRET="your_xfyun_api_secret"

# 3. Start the web app
python -m ai_multiagent_system.ui.app_flask
```

Open `http://127.0.0.1:5000` in your browser.

For offline mode, install Ollama locally and pull a compatible model:

```powershell
ollama pull qwen2.5:7b
$env:OLLAMA_BASE_URL="http://127.0.0.1:11434"
$env:OLLAMA_MODEL="qwen2.5:7b"
python -m ai_multiagent_system.ui.app_flask
```

## RAG Knowledge Base

Put private or public documents under `ai_multiagent_system/data/industry_reports/` locally, then build the index:

```powershell
python -m ai_multiagent_system.rag.ingest_data
```

The raw data directory is ignored by Git by default because it may contain private, licensed, or large files. Upload your own knowledge-base files when deploying the project.

## Environment Variables

| Variable | Required | Description |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | Online mode | DeepSeek API key for analysis and reasoning |
| `XFYUN_APP_ID` | Xfyun PPT mode | Xfyun application ID |
| `XFYUN_API_SECRET` | Xfyun PPT mode | Xfyun API secret |
| `OLLAMA_BASE_URL` | Offline mode | Local Ollama endpoint |
| `OLLAMA_MODEL` | Offline mode | Local model name, default example: `qwen2.5:7b` |
| `FLASK_SECRET_KEY` | Recommended | Flask session secret |
| `FLASK_RUN_HOST` / `FLASK_RUN_PORT` | Optional | Web server host and port |

## Privacy And GitHub Notes

- API keys and Flask secrets are read from environment variables only.
- `.env`, runtime uploads, generated PPT/report files, cache images, vector databases, and raw RAG documents are excluded from Git.
- Do not commit proprietary research reports, customer files, generated cache folders, or local vector-store data.
- Review `.gitignore` before the first `git add` if you want to publish extra demo assets.

## License

This repository does not include a license yet. Add one before public distribution if others are expected to reuse the code.
