from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .repository import analyze_repository, get_cached
from .rag import ask_repository

app=FastAPI(title="RepoMap AI API",version="1.0.0",description="Repository graph analysis and grounded code Q&A")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],allow_methods=["GET","POST"],allow_headers=["Content-Type"])
class AnalyzeRequest(BaseModel): url:str=Field(min_length=1,max_length=500)
class AskRequest(BaseModel): repo:str=Field(min_length=1,max_length=200); question:str=Field(min_length=1,max_length=1000)
@app.get("/api/health")
async def health(): return {"status":"ok"}
@app.post("/api/analyze")
async def analyze(request:AnalyzeRequest):
    try:
        result=await analyze_repository(request.url)
        return {k:v for k,v in result.items() if k!="files"}
    except ValueError as e:raise HTTPException(400,str(e))
    except Exception as e:raise HTTPException(502,"GitHub request failed. Check the repository URL and try again.") from e
@app.get("/api/graph/{repo:path}")
async def graph(repo:str):
    data=get_cached(repo)
    if not data:raise HTTPException(404,"Analyze the repository first.")
    return {k:data[k] for k in ("repo","branch","nodes","edges","stats","warnings")}
@app.get("/api/file")
async def file_details(repo:str=Query(min_length=1,max_length=200),file_path:str=Query(min_length=1,max_length=1000)):
    data=get_cached(repo)
    if not data or file_path not in data["files"]:raise HTTPException(404,"File not found. Analyze the repository first.")
    node=next((n for n in data["nodes"] if n["path"]==file_path),None)
    return {"file":node,"source":data["files"][file_path],"imports":[e for e in data["edges"] if e["source"]==file_path],"dependents":[e for e in data["edges"] if e["target"]==file_path]}
@app.post("/api/ask")
async def ask(request:AskRequest):
    if not get_cached(request.repo):raise HTTPException(404,"Analyze this repository before asking a question.")
    try:return ask_repository(request.repo,request.question)
    except ValueError as e:raise HTTPException(400,str(e))

# Vercel serves the compiled Vite UI and the API from this FastAPI app.
app.frontend("/", directory="dist")
