# Auditor Híbrido IA-Mejorado (GEE Cycle)

Auditor algorítmico diseñado para detectar vulnerabilidades utilizando un ciclo Generador-Executor-Evaluador (GEE) potenciado por LLMs y validadores deterministas.

## 📋 Índice
1. [Instalación](#-instalación)
2. [Guía de la CLI](#-guía-de-la-cli)
3. [Guía de Grafo (Graphify)](#-guía-de-grafo-graphify)
4. [Interfaz Gráfica (GUI)](#-interfaz-gráfica-gui)


## 🚀 Instalación

Este proyecto utiliza un entorno virtual de Python. Se recomienda usar `pip` o `uv`.

```bash
# Clonar el repositorio
git clone <url-del-repo>
cd equipo2_bitacora2

# Crear entorno virtual e instalar dependencias
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Instalar el CLI en modo editable para usar los alias
pip install -e .
```

Tras la instalación, los alias `ce` y `comandoestelar` estarán disponibles en tu entorno.

## 🖥️ Guía de la CLI

Para una guía detallada sobre cómo ejecutar el auditor, sus parámetros de configuración, selección de proveedores y modelos, consulta:
**[docs/cli_guide.md](docs/cli_guide.md)**

## 📊 Guía de Grafo (Graphify)

Para aprender a utilizar Graphify para navegar la estructura del proyecto y realizar consultas semánticas, consulta:
**[docs/graph_guide.md](docs/graph_guide.md)**

## 🖥️ Interfaz Gráfica (GUI)

Para instrucciones paso a paso sobre cómo levantar la interfaz web (FastAPI + HTMX) y usar el panel de supervisión, consulta:
**[docs/gui_guide.md](docs/gui_guide.md)**

---
*Desarrollado para auditoría algorítmica robusta.*
