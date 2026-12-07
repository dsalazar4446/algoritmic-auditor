.PHONY: all setup test audit experiments clean report gui

VENV = ./venv
PYTHON = $(VENV)/bin/python
PYTEST = $(VENV)/bin/pytest
UVICORN = $(VENV)/bin/uvicorn

all: setup test audit experiments

setup:
	@if [ ! -d "$(VENV)" ]; then \
		echo "Creando entorno virtual..."; \
		python3 -m venv $(VENV); \
	fi
	@echo "Instalando dependencias fijadas..."
	@$(PYTHON) -m pip install --quiet --upgrade pip
	@$(PYTHON) -m pip install --quiet -r requirements.txt

test:
	@echo "=========================================================="
	@echo "EJECUTANDO SUITE COMPLETA DE PRUEBAS DETERMINISTAS (PYTEST)"
	@echo "=========================================================="
	@$(PYTEST) -v

audit:
	@echo "=========================================================="
	@echo "EJECUTANDO AGENTE DE AUDITORÍA ALGORÍTMICA (BUCLE GEE)"
	@echo "=========================================================="
	@$(PYTHON) audit_runner.py

experiments:
	@echo "=========================================================="
	@echo "EJECUTANDO BENCHMARKS EXPERIMENTALES Y GENERANDO GRÁFICAS"
	@echo "=========================================================="
	@$(PYTHON) experiments/run_benchmarks.py
	@$(PYTHON) experiments/plot_results.py

gui:
	@echo "Iniciando GUI en http://localhost:8000"
	@$(UVICORN) gui.main:app --reload

report:
	@echo "Verificando artefactos del reporte..."
	@ls -la report/

clean:
	@rm -rf __pycache__ */__pycache__ */*/__pycache__
	@rm -rf .pytest_cache
	@echo "Limpieza completada."
