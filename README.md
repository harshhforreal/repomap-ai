# RepoMap AI

## Why It Exists

Understanding an unfamiliar codebase takes time. RepoMap AI makes the structure easier to see by mapping how files connect, so developers can find their way around a repository and understand changes with less guesswork.

## What It Does

RepoMap AI analyzes a public GitHub repository and displays its files as an interactive dependency graph. It detects local imports in Python, JavaScript, and TypeScript, lets you search and filter the graph, and provides file previews. Ask AI answers questions about the analyzed code and includes source citations.

## What It Uses

- **Frontend:** React, TypeScript, Vite, React Flow, and Dagre
- **API:** Python and FastAPI
- **Repository analysis:** GitHub REST API, Python AST, and Tree-sitter
- **Code Q&A:** LangGraph and LangChain, with Hugging Face embeddings and Chroma support
- **Hosting:** Vercel

## How to Use the App

1. Open the [RepoMap AI app](https://repomap-ai-app.vercel.app).
2. Paste a public GitHub repository URL and select **Analyze repository**.
3. Explore the map. Search for files, filter by language or relationship, and select a node to inspect its source and connections.
4. Open **Ask AI** and ask a question about the repository. Review the cited files in the answer to see its supporting code.
