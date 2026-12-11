# RepoMap AI

## What it does

RepoMap AI analyzes a public GitHub repository and shows its files as an interactive dependency graph. It detects local imports in Python, JavaScript, and TypeScript, lets you filter and inspect files, and answers questions about the repository with source citations.

Live app: [repomap-ai-app.vercel.app](https://repomap-ai-app.vercel.app)

## What it uses

- **Frontend:** React, TypeScript, Vite, React Flow, and Dagre
- **API:** Python and FastAPI
- **Repository analysis:** GitHub REST API, Python AST, and Tree-sitter
- **Code Q&A:** LangGraph and LangChain, with local Hugging Face embeddings and Chroma support
- **Hosting:** Vercel

## How to use it

Open the [live app](https://repomap-ai-app.vercel.app), paste a public GitHub repository URL, and choose **Analyze repository**. Explore the dependency graph, search or filter files, and select a file to view its source and connections. Use **Ask AI** to ask questions about the analyzed codebase.

To run it locally, use Node.js 20+ and Python 3.11+.

1. Install and build the frontend from the project root:

   ```bash
   npm install
   npm run build
   ```

2. Create and activate a Python environment, install the API packages, and start FastAPI from the project root:

   ```bash
   python -m venv .venv
   ```

   Activate the environment (`.venv\\Scripts\\Activate.ps1` in Windows PowerShell, or `source .venv/bin/activate` on macOS/Linux), then run:

   ```bash
   python -m pip install -r backend/requirements.txt
   uvicorn backend.app.main:app --reload --port 8000
   ```

3. In a second terminal, start the frontend:

   ```bash
   npm run dev
   ```

Open the local frontend address printed by Vite (usually `http://localhost:5173`). The frontend sends API requests to the local FastAPI server on port 8000.

For optional local vector search and text generation, install `backend/requirements-ai.txt` in the same Python environment. Model files are downloaded on first use.
