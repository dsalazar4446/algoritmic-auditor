# Guía de Uso del Grafo de Conocimiento (Graphify)

Graphify mapea la estructura de tu código para permitir consultas semánticas avanzadas, ayudándote a entender las relaciones entre módulos y componentes sin necesidad de leer archivos completos.

## 1. Inicialización

Para crear o actualizar el grafo de conocimiento, ejecuta el siguiente comando desde la raíz del proyecto:

```bash
/graphify
```

Este comando analizará el código y generará los archivos de índice en `graphify-out/`.

## 2. Comandos disponibles

Una vez inicializado, puedes usar los siguientes comandos:

*   **Consultar semánticamente:**
    Busca partes del código relacionadas con un concepto.
    ```bash
    /graphify query "pregunta sobre el código" --budget 2000
    ```

*   **Explicar un componente:**
    Obtén una descripción funcional de una clase, archivo o función y sus conexiones.
    ```bash
    /graphify explain "NombreDeClaseOArchivo"
    ```

*   **Ver relaciones entre dos piezas:**
    Descubre cómo se conectan dos elementos del sistema.
    ```bash
    /graphify path "ArchivoA" "ArchivoB"
    ```

> **Nota:** No intentes abrir, leer o hacer `grep` sobre los archivos dentro de `graphify-out/`. Son archivos de índice técnicos y el uso de estas herramientas es la forma correcta y eficiente de interactuar con ellos.
