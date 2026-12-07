# Diagrama de Arquitectura y Flujo de Funcionamiento del Agente Auditor

Este documento ilustra el ciclo de vida, la interacción entre los 6 componentes de ingeniería y el bucle formal **Generador - Ejecutor - Evaluador (GEE)** del Agente de Auditoría Algorítmica (Grupo 2: Búsqueda).

> 💡 **Visor Interactivo con Zoom y Pan:** Para explorar estos diagramas con zoom fluido (rueda del ratón / pinch táctil), arrastre libre (pan), ajuste automático y pantalla completa, abre en tu navegador el archivo:  
> [`docs/diagrama_agente.html`](diagrama_agente.html)

---

## 1. Diagrama de Flujo del Bucle GEE (Ciclo de Auditoría)

```mermaid
flowchart TD
    %% Nodos Iniciales
    START([Inicio: audit_runner.py / AuditLoop]) --> INIT[Inicializar Contexto, Memoria y Esquemas]
    INIT --> LOOP_START{Nueva Iteración<br>iter += 1}

    %% Fase 1: Proponer
    subgraph FASE1 ["1. FASE GENERADOR (Proponer)"]
        LOOP_START --> CTX[ContextBuilder: Inyectar invariantes y cotas]
        CTX --> GEN[Generator: Formular Hipótesis Falsable]
        GEN --> HYP[AuditHypothesis: id, enunciado, invariante]
        HYP --> OPS[Generar Secuencia de Operaciones Críticas]
        HYP --> MEM_REC1[(WorkingMemory / HypothesisTracker)]
    end

    %% Fase 2: Ejecutar
    subgraph FASE2 ["2. FASE EJECUTOR (Ejecutar)"]
        OPS --> SANDBOX[Executor / SandboxRunner: Subproceso Aislado]
        SANDBOX --> TIME_CHK{¿Timeout o<br>Ciclo Infinito?}
        TIME_CHK -- Sí --> TIMEOUT_ERR[Capturar Error: Timeout / Cycle Guard]
        TIME_CHK -- No --> EXEC_OK[Ejecutar ops sobre instancia]
        EXEC_OK --> EXEC_RES[ExecutionResult: éxito, tiempo_ms, estado]
        TIMEOUT_ERR --> EXEC_RES
        EXEC_RES --> DIFF[DifferentialTool: Contrastar con dict / bisect]
    end

    %% Fase 3: Verificar
    subgraph FASE3 ["3. FASE EVALUADOR (Verificar)"]
        DIFF --> EVAL[Evaluator: Inspeccionar Estado Físico]
        EVAL --> VAL_SEL{Tipo Algoritmo}
        VAL_SEL -- Tabla Hash --> HASH_VAL[HashValidator: buckets, factor carga, ciclos]
        VAL_SEL -- BST --> BST_VAL[BSTValidator: orden estricto, aciclicidad, altura]
        HASH_VAL --> CERT[VerificationCertificate: is_valid, violations]
        BST_VAL --> CERT
    end

    %% Fase 4: Refinar / Corregir
    subgraph FASE4 ["4. FASE DE REFLEXIÓN Y EVIDENCIAS"]
        CERT --> VERDICT_CHECK{¿Certificado Válido?}
        VERDICT_CHECK -- No: REFUTED --> FINDING[AuditFinding: Hallazgo Registrado VP/FP]
        FINDING --> COUNTER[Almacenar Contraejemplo en AuditEvidenceStore]
        COUNTER --> UPDATE_TRACKER[HypothesisTracker: Marcar REFUTED]
        VERDICT_CHECK -- Sí: CONFIRMED --> UPDATE_OK[HypothesisTracker: Marcar CONFIRMED]
        UPDATE_TRACKER --> LOG_EV[AuditLogger: Registrar en logs/audit_events.jsonl]
        UPDATE_OK --> LOG_EV
    end

    %% Criterios de Parada
    LOG_EV --> STOP_EVAL[StoppingCriteria: Evaluar 5 Reglas Formales]
    
    subgraph CRITERIA ["Criterios Formales de Parada"]
        STOP_EVAL --> R1["1. Iteración < Mínimo (2) -> Continuar"]
        STOP_EVAL --> R2["2. Elapsed >= 30s -> Parada por Timeout"]
        STOP_EVAL --> R3["3. Refutación Confirmada (en Mutante) -> Parada"]
        STOP_EVAL --> R4["4. Iteración >= Máximo (3-5) -> Parada"]
        STOP_EVAL --> R5["5. Convergencia (Código Sano sin Violaciones) -> Parada"]
    end

    CRITERIA --> DECISION{¿Debe Parar?}
    DECISION -- No --> LOOP_START
    DECISION -- Sí --> REPORT_GEN[Ensamblar AuditReport]

    %% Dictamen Final
    REPORT_GEN --> MATRIX[Calcular Matriz de Confusión: VP, FP, FN, VN]
    MATRIX --> SUMMARY[Dictamen Formal: ACEPTADO / RECHAZADO / MUTANTE_DETECTADO]
    SUMMARY --> END([Fin: Emisión de Reporte y Logs])

    %% Estilos
    style START fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style END fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    style FINDING fill:#ffebee,stroke:#d32f2f,stroke-width:2px
    style CERT fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style MATRIX fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

---

## 2. Mapa Arquitectónico de los 6 Pilares (`agent/`)

```mermaid
graph LR
    subgraph Contexto ["1. CONTEXTO"]
        C1[algorithm_specs.py<br>Invariantes & Cotas] --> CB[context_builder.py]
    end

    subgraph Prompts ["2. PROMPTS"]
        P1[system_prompts.py<br>Semáforo Ético]
        P2[hypothesis_prompts.py<br>Few-Shot & CoT]
        P3[mutation_prompts.py<br>Secuencias Adversarias]
    end

    subgraph Loop ["3. LÓGICA DEL BUCLE"]
        L1[audit_loop.py<br>Orquestador GEE]
        L2[stopping_criteria.py<br>5 Reglas Formales]
    end

    subgraph Tools ["4. HERRAMIENTAS"]
        T1[sandbox_runner.py<br>Subproceso & Timeout]
        T2[validator_tool.py<br>Certificadores Lógicos]
        T3[differential_tool.py<br>Oráculos dict/bisect]
    end

    subgraph Memoria ["5. MEMORIA & ESTADO"]
        M1[working_memory.py<br>Estado Corto Plazo]
        M2[hypothesis_tracker.py<br>Histórico Hipótesis]
        M3[audit_evidence_store.py<br>Contraejemplos & Matriz]
    end

    subgraph Esquemas ["6. ESQUEMAS PYDANTIC"]
        S1[hypothesis.py]
        S2[execution.py]
        S3[verification.py]
        S4[audit_report.py]
    end

    %% Conexiones principales
    Contexto --> Loop
    Prompts --> Loop
    Esquemas --> Loop
    Loop <--> Tools
    Loop <--> Memoria
    Loop --> Log[(logs/audit_events.jsonl)]
```

---

## 3. Resumen de Flujo de Datos

1. **Entrada:** Una implementación candidata (`ChainingHashTable` o `BinarySearchTree`), sea código de referencia o un mutante del banco (M1-M6).
2. **Generación:** El `Generator` consulta `ContextBuilder` y los `Prompts` para producir una `AuditHypothesis` formal tipada en Pydantic.
3. **Ejecución:** El `Executor` corre las operaciones en `SandboxRunner` protegiendo contra bucles infinitos.
4. **Verificación:** El `Evaluator` ejecuta `HashValidator` o `BSTValidator`, los cuales inspeccionan la memoria física en $O(n)$ y emiten un `VerificationCertificate` inmutable.
5. **Decisión y Memoria:** Si el veredicto es `REFUTED`, se extrae el contraejemplo reproducible y se registra un `AuditFinding`. La memoria persiste los certificados y calcula la matriz de confusión.
6. **Parada:** `StoppingCriteria` evalúa las 5 reglas (respetando siempre el mínimo de 2 iteraciones) y emite el `AuditReport` final.
