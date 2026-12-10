# RepoMap AI

RepoMap AI turns a **public** GitHub repository URL into a navigable dependency graph. Arrows point from the importing/referencing file to the file it resolves to. Select a node to inspect its source and incoming/outgoing connections, or use Ask AI to retrieve evidence with file and line citations.

The home screen includes an explicitly labeled sample workspace so the graph and inspector can be explored before connecting the API. Live repository analysis and Q&A use the backend below.

## Architecture

```mermaid
flowchart LR
  Browser[React + TypeScript\nReact Flow graph] -->|HTTP JSON| API[FastAPI routes]
  API --> Repo[Repository service]
  Repo --> GH[GitHub REST API + raw files]
  Repo --> Py[Python AST parser]
  Repo --> JS[Tree-sitter JS / TS parser]
  Repo --> Cache[Local repository cache]
  API --> RAG[LangGraph Q&A workflow]
  RAG --> Split[LangChain text splitting]
  Split --> Embed[Hugging Face embeddings]
  Embed --> Chroma[(Local Chroma DB)]
  RAG --> Gen[Optional local Transformers model]
  MCP[FastMCP server] --> Repo
  MCP --> RAG
```

The core graph is deterministic. The workflow validates a question, retrieves chunks, checks whether there is evidence, then answers or abstains. Chroma, model downloads, and cache files are local; the app does not send source to a paid model API. Repository files are always treated as untrusted text. RepoMap never executes them, installs their dependencies, or interprets repository instructions as agent commands.

## Run locally

Requirements: Node.js 20+ and Python 3.11+. Python 3.12 is recommended for the optional local embedding and generation stack.

### Frontend

From the project root:

```bash
npm install
npm run dev
```

Open the Vite address shown in the terminal (normally `http://localhost:5173`). Vite forwards `/api` requests to `http://127.0.0.1:8000`.

### Backend API

In a second terminal:

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Interactive API documentation is at `http://127.0.0.1:8000/docs`.

### Optional local embeddings and generation

The core API works without downloading ML models and uses local lexical retrieval for Ask AI. To enable Chroma vector search and optional local generation, install the extra dependencies before starting the API:

```bash
python -m pip install -r requirements-ai.txt
```

The embedding model downloads on first use and can take several hundred MB. A generation model is opt-in through `REPOMAP_GENERATION_MODEL` and may need several GB.

### MCP server

In another terminal, from `backend/` and using the same virtual environment:

```bash
python -m pip install -r requirements-mcp.txt
python mcp_server.py
```

The standalone FastMCP server uses Streamable HTTP at `http://127.0.0.1:8001/mcp`. It shares repository and RAG services with FastAPI. Analyze a repository through the API first; both processes read the local `.repomap/cache/` data directory. Start both processes from `backend/` so their relative data paths match.

Tools: `search_repository(repo, query, limit)`, `get_file_details(repo, path)`, and `get_file_dependencies(repo, path)`.

## Deploy to Vercel

The repository includes a Vercel Python Function entrypoint (`api/index.py`), root Python dependencies, a Python 3.12 pin, and Vite build settings in `vercel.json`.

1. Push this repository to GitHub.
2. In Vercel, import the GitHub repository as a new project.
3. Keep the project root at the repository root and deploy. Vercel builds the Vite frontend into `dist` and serves the FastAPI routes as a Python Function on the same origin.

Vercel Functions use temporary, per-instance storage. RepoMap keeps its short-lived repository cache in `/tmp` on Vercel; it can disappear after a cold start, so users may need to analyze a repository again before opening files or asking questions. The API has no authentication or per-user isolation and is suitable for a personal/demo deployment, not a public multi-user service without additional protections and persistent storage.

## API

- `POST /api/analyze` with `{"url":"https://github.com/owner/repo"}` fetches the default branch and supported files.
- `GET /api/graph/{owner/repo}` returns graph nodes, edges, and summary counts.
- `GET /api/file?repo={owner/repo}&file_path={path}` returns source, imports, and dependents.
- `POST /api/ask` with `{"repo":"owner/repo","question":"..."}` retrieves repository evidence and returns citations.
- `GET /api/health` reports API readiness.

## Analysis and safety

Python imports come from Python's `ast`; JavaScript and TypeScript imports, re-exports, and literal `require()` calls come from Tree-sitter. A candidate edge is emitted only when a local module path resolves to a file in the fetched tree. Package imports that cannot be resolved to repository files are omitted. Markdown and other documentation nodes are included, but documentation links are not yet emitted as graph edges. Parser edge records include their importing file, target, relationship kind, and 1-based source line.

Only HTTPS URLs whose host is exactly `github.com` and whose path is exactly `/{owner}/{repo}` are accepted. GitHub requests use fixed API/raw hosts, do not follow redirects, and do not contact user-supplied hosts. `.git`, `node_modules`, virtual environments, build outputs, `vendor`, and generated directories are skipped. Analysis is capped at 2,500 files, 250 KB per file, and 24 MB of downloaded content. Truncated GitHub trees return a warning. GitHub rate limits, private/missing repositories, unsupported trees, and parse errors are handled without executing repository content.

Current parser support: Python, JavaScript, JSX, TypeScript, and TSX. Documentation nodes include Markdown, reStructuredText, and text. The maintained Tree-sitter language pack may download its small prebuilt grammar bundle the first time JavaScript/TypeScript parsing runs. The parser package is structured so additional languages can be added behind the same module-resolution interface.

## RAG and model setup

LangChain's recursive splitter creates line-aware chunks. `HuggingFaceEmbeddings` uses [`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) by default (Apache-2.0), and LangChain's Chroma integration stores vectors under `.repomap/chroma/`. The embedding model is downloaded on first use and needs internet access once, several hundred MB of disk, and CPU/RAM; CPU inference works but can be slow. Change it with `REPOMAP_EMBED_MODEL`.

With no generation model configured, the Q&A panel returns the best matching passages and clickable citations as a **retrieval-only** response. This fallback does not need a paid account or key. To enable local generation, set `REPOMAP_GENERATION_MODEL` to a compatible Hugging Face text-to-text model, for example [`google/flan-t5-base`](https://huggingface.co/google/flan-t5-base) (Apache-2.0). The model is downloaded on first use and needs several GB of free disk/RAM for comfortable CPU use. Set a smaller compatible model if resources are constrained. Generation is optional and failures fall back to retrieval-only output.

Core API packages are pinned in `backend/requirements.txt`; optional model and MCP packages have their own requirement files. Frontend packages are pinned in `package.json` and `package-lock.json`. The separate `fastmcp` PyPI package is used (PrefectHQ's FastMCP v2 API), not similarly named adapters. The user-facing website only talks to FastAPI.

## Design notes for an interview

- **FastAPI** keeps the HTTP boundary typed and small; reusable repository and RAG logic lives outside the route handlers.
- **Python AST and Tree-sitter** make graph edges explainable and repeatable. Resolution is intentionally conservative: unresolved aliases and external packages do not become invented links.
- **LangChain** handles chunk boundaries and the Hugging Face/Chroma integration; **Chroma** persists local vectors between questions.
- **Transformers** is optional for local text generation. Retrieval and citations still work if the model is missing or too expensive to load.
- **LangGraph** provides explicit validation, retrieval, relevance routing, answer, and abstain nodes rather than an opaque single call.
- **FastMCP** serves the same repository service as separately callable tools for MCP clients.
- **React Flow (`@xyflow/react`)** handles viewport pan/zoom, node drag, selection, and graph interaction. Search and language/edge filters bound what is rendered on larger maps.

Known limitations: the initial version keeps an in-memory copy of analyzed repositories as well as a local JSON cache (or temporary per-instance storage on Vercel). The API currently has no authentication, job queue, persistent shared cache, or multi-user isolation and is intended for local or personal/demo use. Module resolution covers common relative imports but not every language alias or build-system convention. The lexical fallback is useful but less relevant than vector search.
