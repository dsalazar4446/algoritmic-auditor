"""Opt-in preview for standalone design proposals, without replacing the app UI.

Run: python -m uvicorn gui.design_preview:app --port 8001
"""
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from gui.main import app

app.mount('/designs', StaticFiles(directory=Path(__file__).parent / 'templates' / 'designs', html=True), name='design-proposals')
