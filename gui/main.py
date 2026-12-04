from fastapi import FastAPI, WebSocket, Form, File, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse, JSONResponse
import os
import asyncio

from gui.services.audit_service import AuditService

app = FastAPI()

app.mount("/static", StaticFiles(directory="gui/static"), name="static")
templates = Jinja2Templates(directory="gui/templates")

@app.get("/")
async def get_index(request: Request):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(base_dir, "templates", "index.html")
    with open(template_path, "r") as f:
        html = f.read()
    return HTMLResponse(html)

@app.post("/api/audit")
async def trigger_audit(request: Request, target: str = Form(...)):
    result = await AuditService.run_audit(target)
    return JSONResponse(result)

@app.post("/api/audit/enhanced")
async def trigger_enhanced_audit(
    request: Request,
    target: str = Form(...),
    problem_statement: str = Form(""),
    provider: str = Form("auto"),
    model: str = Form(""),
    code_file: UploadFile = File(None),
):
    """Enhanced audit with LLM integration."""
    code_path = None
    if code_file and code_file.filename:
        # Save uploaded file temporarily
        import tempfile
        with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.py') as tmp:
            content = await code_file.read()
            tmp.write(content)
            code_path = tmp.name

    try:
        result = await AuditService.run_enhanced_audit(
            target=target,
            problem_statement=problem_statement if problem_statement else None,
            code_path=code_path,
            provider=provider,
            model=model if model else None,
        )
        return JSONResponse(result)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)
    finally:
        # Clean up temp file
        if code_path and os.path.exists(code_path):
            os.unlink(code_path)

@app.get("/api/models")
async def list_models():
    """List available LLM models."""
    # This could query Ollama/OmniRoute for available models
    return {
        "ollama": ["qwen2.5-coder:14b", "codellama:13b", "deepseek-coder:14b"],
        "omniroute": ["auto", "claude-sonnet-4", "gpt-4o"],
    }

@app.websocket("/api/logs/ws")
async def websocket_logs(websocket: WebSocket):
    await websocket.accept()
    logs = AuditService.get_last_logs()
    for log in logs:
        await websocket.send_json(log)

    while True:
        await asyncio.sleep(1)
