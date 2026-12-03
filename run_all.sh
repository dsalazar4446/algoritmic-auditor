#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Script de Ejecución Unificada - Agente de Auditoría Algorítmica (Grupo 2)
# Permite reproducir toda la suite y experimentos desde un clon limpio.
# ==============================================================================

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${PROJECT_DIR}"

VENV_DIR="${PROJECT_DIR}/venv"
PYTHON_BIN="${VENV_DIR}/bin/python"
PYTEST_BIN="${VENV_DIR}/bin/pytest"

echo "================================================================================"
echo "SISTEMA DE AUDITORÍA ALGORÍTMICA: TABLA HASH Y BST (GRUPO 2: BÚSQUEDA)"
echo "Repositorio: Equipo 2 - Bitácora 2"
echo "Fecha de ejecución: $(date)"
echo "================================================================================"

# 1. Configuración de Entorno Virtual Aislado
if [ ! -d "${VENV_DIR}" ]; then
    echo "[1/4] Creando entorno virtual aislado en ${VENV_DIR}..."
    python3 -m venv "${VENV_DIR}"
fi

echo "[1/4] Verificando dependencias en entorno virtual..."
"${PYTHON_BIN}" -m pip install --quiet --upgrade pip
"${PYTHON_BIN}" -m pip install --quiet -r requirements.txt

# 2. Ejecución de Pruebas Unitarias, Negativas, Diferenciales y PBT
echo ""
echo "[2/4] Ejecutando suite completa de pruebas formales (Pytest + Hypothesis)..."
"${PYTEST_BIN}" -v

# 3. Ejecución del Agente Auditor sobre Referencias y Mutantes
echo ""
echo "[3/4] Ejecutando bucle GEE del Agente Auditor (Audit Runner CLI)..."
"${PYTHON_BIN}" audit_runner.py

# 4. Benchmarks Experimentales y Generación de Gráficas Estadísticas
echo ""
echo "[4/4] Ejecutando benchmarks de rendimiento y generando figuras estadísticas..."
"${PYTHON_BIN}" experiments/run_benchmarks.py
"${PYTHON_BIN}" experiments/plot_results.py

echo ""
echo "================================================================================"
echo "EJECUCIÓN COMPLETADA EXITOSAMENTE"
echo "Artefactos generados:"
echo " - Registro estructurado de auditoría: logs/audit_events.jsonl"
echo " - Semáforo y bitácora ética de IA:    logs/ia_registry.md"
echo " - Datos de benchmarks:                 experiments/data/benchmark_results.json"
echo " - Gráficas generadas:                  experiments/plots/*.png"
echo "================================================================================"
