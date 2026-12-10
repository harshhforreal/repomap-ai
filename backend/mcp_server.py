"""Separate FastMCP server exposing the shared repository services."""
from fastmcp import FastMCP
from app.repository import get_cached
from app.rag import _make_chunks, _retrieve

mcp=FastMCP("RepoMap AI Repository Tools")
@mcp.tool
def search_repository(repo: str, query: str, limit: int = 6) -> list[dict]:
    """Search code and documentation in an already analyzed repository."""
    data=get_cached(repo)
    if not data:return [{"error":"Analyze the repository in the API first."}]
    hits=_retrieve(query,_make_chunks(data["files"]),repo)
    return hits[:max(1,min(limit,20))]
@mcp.tool
def get_file_details(repo: str, path: str) -> dict:
    """Return a source preview and metadata for a file in the analyzed repository."""
    data=get_cached(repo)
    if not data or path not in data["files"]:return {"error":"File not found. Analyze the repository first."}
    node=next((n for n in data["nodes"] if n["path"]==path),None)
    return {"file":node,"source":data["files"][path],"imports":[e for e in data["edges"] if e["source"]==path],"dependents":[e for e in data["edges"] if e["target"]==path]}
@mcp.tool
def get_file_dependencies(repo: str, path: str) -> dict:
    """Return outgoing imports and inbound dependents with supporting source lines."""
    data=get_cached(repo)
    if not data:return {"error":"Analyze the repository in the API first."}
    return {"imports":[e for e in data["edges"] if e["source"]==path],"dependents":[e for e in data["edges"] if e["target"]==path]}
if __name__=="__main__":mcp.run(transport="http",host="127.0.0.1",port=8001)
