from fastapi import FastAPI, WebSocket
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
import os
import asyncio

from gui.services.audit_service import AuditService

app = FastAPI()

app.mount("/static", StaticFiles(directory="gui/static"), name="static")
templates = Jinja2Templates(directory="gui/templates")

@app.get("/")
async def get_index(request: Request):
    # Based on the error, it's very specific to Jinja2 3.0.1
    # TypeError: cannot use 'tuple' as a dict key (unhashable type: 'dict')
    # This usually happens when passing a context dict that has unhashable keys,
    # OR when the method signature is mismatched in a way that Jinja
    # receives a tuple instead of a dict for context.
    # I will try bypassing templates.TemplateResponse entirely to isolate.

    from fastapi.responses import HTMLResponse
    with open("gui/templates/index.html", "r") as f:
        html = f.read()
    return HTMLResponse(html)

@app.post("/api/audit")
async def trigger_audit(request: Request, target: str):
    result = await AuditService.run_audit(target)
    return templates.TemplateResponse("results.html", {
        "request": request,
        "summary": result.get("summary", "Sin resumen"),
        "detection_matrix": result.get("detection_matrix", {})
    })

@app.websocket("/api/logs/ws")
async def websocket_logs(websocket: WebSocket):
    await websocket.accept()
    logs = AuditService.get_last_logs()
    for log in logs:
        await websocket.send_json(log)

    while True:
        await asyncio.sleep(1)
