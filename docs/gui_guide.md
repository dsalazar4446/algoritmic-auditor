# Guía de Uso: Interfaz Web (GUI)

La interfaz web del "Comando Estelar" proporciona un panel de supervisión en tiempo real para visualizar el ciclo GEE (Generador-Executor-Evaluador) durante las auditorías.

![Captura de la GUI](tool-results/mcp-Claude_Browser-blob-1796642949239-u4m8la.jpg)

## Paso a Paso: Cómo usar la GUI

1.  **Iniciar el servidor:**
    Ejecuta el siguiente comando en tu terminal para arrancar la interfaz:
    ```bash
    make gui
    # o directamente
    uvicorn gui.main:app --reload
    ```

2.  **Acceso:**
    Abre tu navegador en `http://localhost:8000`.

3.  **Configuración de Auditoría:**
    *   Haz clic en el botón **"+ Nueva auditoría"** (esquina superior derecha).
    *   Se abrirá un modal para configurar el algoritmo objetivo (`HASH_TABLE` o `BST`) y la declaración del problema.

4.  **Supervisión en Tiempo Real:**
    *   Una vez iniciada la auditoría, verás el **Ciclo GEE en vivo** en el panel central.
    *   El sistema mostrará el progreso a través de las 6 fases:
        1.  Especificación
        2.  Generación
        3.  Ejecución
        4.  Validación
        5.  Causa raíz
        6.  Evidencia
    *   Cada fase se irá marcando a medida que se procesen los eventos.

5.  **Registro de Eventos:**
    *   A la derecha, en el **"Registro de eventos"**, podrás ver el detalle de cada paso.
    *   Puedes usar el filtro de búsqueda para filtrar eventos específicos o tipos de fase.

6.  **Inspección:**
    *   Haz clic en cualquiera de las fases del ciclo GEE para inspeccionar los detalles técnicos, resultados de LLM y certificados de validación asociados a esa fase.
