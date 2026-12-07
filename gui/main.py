from fastapi import FastAPI, WebSocket, Form, File, UploadFile, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse, JSONResponse
import os
import asyncio

from gui.services.audit_service import AuditService
from agent.llm.errors import public_error
from gui.services.ws_manager import get_ws_manager

from gui.input_safety import AuditBodyLimit, prepare_upload, form_options
from agent.runs.registry import RunCapacityError
from agent.llm.safety import SafetyViolation

app = FastAPI()
app.add_middleware(AuditBodyLimit)

app.mount("/static", StaticFiles(directory="gui/static"), name="static")
templates = Jinja2Templates(directory="gui/templates")

@app.get("/")
async def get_index(request: Request):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    template_path = os.path.join(base_dir, "templates", "designs", "observatorio.html")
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
    audit_mode: str = Form('enhanced'),
    problem_statement: str = Form(""),
    provider: str = Form("auto"),
    model: str = Form(""),
    code_file: UploadFile = File(None),
    output_language: str = Form('es'),
    coverage_profile: str = Form('standard'),
    seed: str = Form(''),
):
    """Enhanced audit with LLM integration."""
    code_path = None
    try:
        options = form_options(output_language, coverage_profile, seed)
        if audit_mode not in ('classic', 'enhanced'):
            raise ValueError('Invalid audit mode')
    except ValueError:
        if code_file is not None:
            await code_file.close()
        return JSONResponse({'error': 'Opciones de auditoría no válidas.'}, status_code=400)
    try:
        code_path = await prepare_upload(problem_statement, model, code_file)
    except SafetyViolation as error:
        return JSONResponse({'error': str(error)}, status_code=error.status_code)

    try:
        result = await AuditService.run_enhanced_audit(
            target=target,
            problem_statement=problem_statement if problem_statement else None,
            code_path=code_path,
            provider=provider,
            model=model if model else None, audit_mode=audit_mode,
            **options.model_dump(),
        )
        return JSONResponse(result)
    except RunCapacityError:
        return JSONResponse({'error': 'No hay capacidad para otra auditoría.'}, status_code=409)
    except Exception as e:
        return JSONResponse({"error": public_error(e)}, status_code=500)
    finally:
        # Clean up temp file
        if code_path and os.path.exists(code_path):
            os.unlink(code_path)

@app.get("/api/models")
async def list_models(provider: str = Query("auto", pattern="^(auto|ollama|omniroute)$")):
    """Discover actual catalogs without generating text or exposing credentials."""
    from agent.llm.config import LLMConfig
    from agent.llm.providers import OllamaProvider, OmniRouteProvider

    # Bound the connection check separately from long-running generation.
    config = LLMConfig(timeout_seconds=5, max_retries=0)
    result = {"ollama": [], "omniroute": [], "status": {},
              "defaults": {"ollama": config.default_model,
                           "omniroute": config.omniroute_model or "auto"}}

    async def discover(name, provider_class):
        client = provider_class(config)
        try:
            available = await client.health_check()
            result[name] = client.get_available_models() if available else []
            result["status"][name] = {
                "available": available,
                "message": "Catálogo consultado; generación no comprobada." if available
                else "No disponible. Comprueba el servicio, la URL y las credenciales del servidor.",
            }
        finally:
            await client.close()

    classes = {"ollama": OllamaProvider, "omniroute": OmniRouteProvider}
    selected = classes.items() if provider == "auto" else [(provider, classes[provider])]
    await asyncio.gather(*(discover(name, cls) for name, cls in selected))
    return result

@app.websocket("/api/logs/ws")
async def websocket_logs(websocket: WebSocket, run_id: str = Query(None)):
    """WebSocket endpoint for real-time event streaming with session isolation.

    Clients connect with ?run_id= parameter to receive events for that specific audit run.
    If run_id is not provided, a new one is generated.
    """
    ws_manager = get_ws_manager()
    run_id = await ws_manager.connect(websocket, run_id=run_id)

    try:
        # Keep connection alive - events are pushed via EventBus subscription
        while True:
            await websocket.receive_text()
    except Exception:
        pass
    finally:
        ws_manager.disconnect(websocket)


@app.post("/api/audit/enhanced/stream")
async def trigger_enhanced_audit_stream(
    request: Request,
    target: str = Form(...),
    audit_mode: str = Form("enhanced"),
    problem_statement: str = Form(""),
    provider: str = Form("auto"),
    model: str = Form(""),
    code_file: UploadFile = File(None),
    output_language: str = Form('es'),
    coverage_profile: str = Form('standard'),
    seed: str = Form(''),
):
    """Start a run; the background task owns its uploaded source file."""
    code_path = None
    try:
        options = form_options(output_language, coverage_profile, seed)
        if audit_mode not in ('classic', 'enhanced'):
            raise ValueError('Invalid audit mode')
    except ValueError:
        if code_file is not None:
            await code_file.close()
        return JSONResponse({'error': 'Opciones de auditoría no válidas.'}, status_code=400)
    try:
        code_path = await prepare_upload(problem_statement, model, code_file)
    except SafetyViolation as error:
        return JSONResponse({'error': str(error)}, status_code=error.status_code)

    try:
        run_id = await AuditService.run_enhanced_audit_streaming(
            target=target,
            problem_statement=problem_statement if problem_statement else None,
            code_path=code_path,
            provider=provider,
            model=model if model else None,
            audit_mode=audit_mode,
            cleanup_code=True,
            **options.model_dump(),
        )
        return JSONResponse({"run_id": run_id, "status": "started"})
    except RunCapacityError:
        if code_path:
            os.unlink(code_path)
        return JSONResponse({'error': 'No hay capacidad para otra auditoría.'}, status_code=409)
    except asyncio.CancelledError:
        if code_path and os.path.exists(code_path):
            os.unlink(code_path)
        raise
    except Exception as e:
        if code_path and os.path.exists(code_path):
            os.unlink(code_path)
        return JSONResponse({"error": public_error(e)}, status_code=400)


@app.get('/api/audit/runs/{run_id}/report')
async def run_report(run_id: str):
    snapshot = AuditService.registry().get(run_id)
    if snapshot is None:
        return JSONResponse({'error': 'Auditoría no encontrada o expirada.'}, status_code=404)
    return snapshot.model_dump(mode='json')


@app.get("/api/audit/runs/{run_id}/events")
async def run_events(run_id: str, after: int = Query(0, ge=0)):
    from agent.events.bus import get_event_bus
    events = get_event_bus().history(run_id, after)
    if events is None:
        return JSONResponse({"error": "Auditoría no encontrada o historial expirado."}, status_code=404)
    return {"events": [event.model_dump(mode="json") for event in events]}


@app.post("/api/audit/runs/{run_id}/cancel")
async def cancel_run(run_id: str):
    if not AuditService.cancel(run_id):
        return JSONResponse({"error": "La auditoría ya terminó o no existe."}, status_code=404)
    return {"status": "cancelling"}
