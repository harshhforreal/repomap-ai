"""Safe GitHub fetching and deterministic graph construction."""
from __future__ import annotations
import asyncio, json, os, re
from pathlib import Path
from pathlib import PurePosixPath
from urllib.parse import urlparse
import httpx
from .parsers import parse_python, parse_javascript

SKIP = {".git", "node_modules", "venv", ".venv", "dist", "build", "vendor", "coverage", "__pycache__", "target"}
SOURCE_EXT = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}
DOC_NAMES = {"readme", "contributing", "changelog", "license", "architecture", "security"}
MAX_FILES, MAX_BYTES, MAX_FILE_BYTES = 2500, 24_000_000, 250_000
REPOS: dict[str, dict] = {}

def _cache_dir() -> Path:
    return Path("/tmp/repomap/cache") if os.getenv("VERCEL") else Path(".repomap/cache")

def parse_repo_url(url: str) -> tuple[str, str]:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname != "github.com" or parsed.port or parsed.username or parsed.password:
        raise ValueError("Use an https://github.com/{owner}/{repo} public repository URL.")
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) != 2 or any(not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", p) for p in parts) or parts[0] in {"settings", "login", "orgs", "marketplace"}:
        raise ValueError("URL must point directly to a public github.com/{owner}/{repo} repository.")
    return parts[0], parts[1].removesuffix(".git")

def language_for(path: str) -> tuple[str, str] | None:
    ext = PurePosixPath(path).suffix.lower()
    if ext in {".py"}: return ("Python", "source")
    if ext in {".js", ".jsx", ".mjs", ".cjs"}: return ("JavaScript", "source")
    if ext in {".ts", ".tsx"}: return ("TypeScript", "source")
    name = PurePosixPath(path).name.lower()
    if ext in {".md", ".rst", ".txt"} or name.startswith("readme") or name.split(".")[0] in DOC_NAMES:
        return ("Markdown", "docs")
    return None

def _resolve(path: str, module: str, all_paths: set[str], level: int = 0) -> str | None:
    if module.startswith((".", "/")):
        candidate = str(PurePosixPath(path).parent.joinpath(module)) if module.startswith(".") else module.lstrip("/")
        candidate = str(PurePosixPath(candidate))
        ext = PurePosixPath(candidate).suffix
        tries = [candidate] if ext else [candidate + x for x in (".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")]
        tries += [candidate.rstrip("/") + "/index" + x for x in (".py", ".ts", ".tsx", ".js", ".jsx")]
        return next((x for x in tries if x in all_paths), None)
    if level:
        base=PurePosixPath(path).parent
        for _ in range(max(level-1,0)): base=base.parent
        candidate=str(base.joinpath(module.replace(".","/")))
        tries=[candidate+x for x in (".py",".ts",".tsx",".js",".jsx",".mjs",".cjs")]
        tries += [candidate.rstrip("/")+"/__init__.py",candidate.rstrip("/")+"/index.ts",candidate.rstrip("/")+"/index.js"]
        return next((x for x in tries if x in all_paths),None)
    dotted = module.replace(".", "/")
    tries = [dotted + x for x in (".py", ".ts", ".tsx", ".js", ".jsx")]
    return next((x for x in tries if x in all_paths), None)

async def analyze_repository(url: str) -> dict:
    owner, repo = parse_repo_url(url)
    key = f"{owner}/{repo}"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "RepoMap-AI"}
    async with httpx.AsyncClient(timeout=25, follow_redirects=False, headers=headers) as client:
        meta_res = await client.get(f"https://api.github.com/repos/{owner}/{repo}")
        if meta_res.status_code == 404: raise ValueError("Repository not found, private, or unavailable. RepoMap supports public repositories only.")
        if meta_res.status_code == 403: raise ValueError("GitHub rate limit reached. Try again later.")
        meta_res.raise_for_status(); meta = meta_res.json(); branch = meta.get("default_branch")
        if not branch: raise ValueError("GitHub did not provide a default branch for this repository.")
        tree_res = await client.get(f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}", params={"recursive": "1"})
        if tree_res.status_code == 403: raise ValueError("GitHub rate limit reached while fetching the repository tree.")
        tree_res.raise_for_status(); tree = tree_res.json()
        candidates=[]
        for item in tree.get("tree", []):
            path=item.get("path", "")
            if item.get("type") != "blob" or any(part.lower() in SKIP for part in PurePosixPath(path).parts): continue
            kind=language_for(path)
            if not kind or item.get("size", 0)>MAX_FILE_BYTES: continue
            candidates.append({"path":path,"language":kind[0],"kind":kind[1],"size":item.get("size",0)})
            if len(candidates)>=MAX_FILES: break
        if not candidates: raise ValueError("No supported Python, JavaScript, TypeScript, or documentation files were found.")
        if tree.get("truncated"): candidates=candidates[:min(len(candidates),MAX_FILES)]
        total=0; files={}
        sem=asyncio.Semaphore(12)
        async def fetch(item):
            nonlocal total
            async with sem:
                raw=f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{item['path']}"
                response=await client.get(raw)
                if response.status_code!=200: return
                content=response.content
                if len(content)>MAX_FILE_BYTES: return
                total+=len(content)
                if total<=MAX_BYTES: files[item["path"]]=response.text
        await asyncio.gather(*(fetch(x) for x in candidates))
    if not files: raise ValueError("No supported files could be downloaded within the size limits.")
    nodes=[]; path_by_id={x["path"]:x for x in candidates if x["path"] in files}
    for path,item in path_by_id.items(): nodes.append({"id":path,"path":path,"language":item["language"],"kind":item["kind"],"lines":len(files[path].splitlines())})
    paths=set(path_by_id); edges=[]
    for path,item in path_by_id.items():
        ext=PurePosixPath(path).suffix.lower()
        if ext not in SOURCE_EXT: continue
        imports=parse_python(files[path]) if ext==".py" else parse_javascript(files[path],ext)
        for found in imports:
            target=_resolve(path,found["module"],paths,found.get("level",0))
            if target and target!=path:
                edges.append({"source":path,"target":target,"type":found["type"],"line":found["line"]})
    result={"repo":key,"branch":branch,"nodes":nodes,"edges":edges,"files":files,"stats":{"files":len(nodes),"edges":len(edges),"docs":sum(n["kind"]=="docs" for n in nodes)},"warnings":(["GitHub marked the recursive tree as truncated; the graph may be incomplete."] if tree.get("truncated") else [])}
    REPOS[key]=result
    cache_dir=_cache_dir()
    cache_dir.mkdir(parents=True,exist_ok=True)
    cache_name=re.sub(r"[^A-Za-z0-9_.-]","_",key)+".json"
    (cache_dir/cache_name).write_text(json.dumps(result),encoding="utf-8")
    return result

def get_cached(repo: str) -> dict | None:
    key=repo.strip().strip("/")
    if key in REPOS:return REPOS[key]
    safe=re.sub(r"[^A-Za-z0-9_.-]","_",key)+".json"
    try:
        value=json.loads((_cache_dir()/safe).read_text(encoding="utf-8"))
        if value.get("repo")==key: REPOS[key]=value; return value
    except (OSError,ValueError): pass
    return None
