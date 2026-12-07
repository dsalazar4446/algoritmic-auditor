# Guía Completa CLI: `ce` / `comandoestelar`

El auditor híbrido expone dos aliases equivalentes: `ce` (corto) y `comandoestelar` (descriptivo). Ambos ejecutan `audit_runner_enhanced.py:main()`.

---

## Modos de Operación

| Modo | Flags | Descripción |
|------|-------|-------------|
| **Problema NL** | `--target X --problem "..."` | Especificas el algoritmo en lenguaje natural; el *Problem Statement Engine* extrae la `FormalSpec` y el GEE la audita. |
| **Archivo de código** | `--target X --code-file ./archivo.py` | Extrae la spec desde tu implementación Python y la audita. |
| **Mutante específico** | `--target X --mutant M1 [--problem "..."]` | Audita un mutante conocido del banco (M1–M6). Opcional: añade contexto con `--problem`. |
| **Banco completo** | `--full [--target X]` | Ejecuta toda la suite: referencias + 6 mutantes × 2 algoritmos = 14 auditorías. |
| **Solo determinista** | `--no-hybrid` | Desactiva LLM; solo validador determinista (útil sin Ollama/keys). |

---

## Referencia de Argumentos

### Selección de objetivo
```
-t, --target {HASH_TABLE,BST,hash,bst}   # Algoritmo a auditar
-m, --mutant {M1,M2,M3,M4,M5,M6}         # Mutante específico (requiere --target)
--full                                   # Suite completa
```

### Entrada de problema
```
-p, --problem TEXT     # Declaración en lenguaje natural
-c, --code-file PATH   # Ruta a archivo .py con tu implementación
```

### Configuración LLM
```
--provider {ollama,omniroute,auto}   # Proveedor (default: auto)
--model NAME                         # Override modelo (ej: qwen2.5-coder:14b)
--no-hybrid                          # Desactiva GEE híbrido (solo determinista)
--no-fallback                        # Sin fallback determinista si LLM falla
--temperature FLOAT                  # Temperatura (default: 0.1)
--timeout SECONDS                    # Timeout request (default: 120)
```

### Salida y control
```
-v, --verbose                        # Detalles del bucle GEE
--output-language {es,en}            # Idioma reporte (default: es)
--coverage-profile {standard,legacy} # Perfil cobertura (default: standard)
--seed INT                           # Seed determinista (0..2^64-1)
-h, --help                           # Ayuda completa
```

---

## Proveedores LLM Soportados

| Proveedor | Configuración | Modelos típicos |
|-----------|---------------|-----------------|
| **Ollama** | Local, sin keys | `qwen2.5-coder:14b`, `codellama:13b`, `deepseek-coder:33b` |
| **OmniRoute** | Via gateway OmniRoute | Cualquier modelo registrado en OmniRoute |
| **Auto** | Detecta Ollama local u OmniRoute | — |

> **Nota:** OpenAI, Anthropic, Gemini están implementados en `agent/llm/providers.py` pero no expuestos aún en CLI. Se habilitan vía config programática.

---

## Mutantes del Banco

### Hash Table (M1–M3)
| ID | Mutación | Qué rompe |
|----|----------|-----------|
| M1 | `MutatedHashTableHashFailure` | Hash function devuelve constante → colisiones totales |
| M2 | `MutatedHashTableRehashLoss` | Rehash pierde entradas durante resize |
| M3 | `MutatedHashTableBrokenChain` | `delete` rompe encadenamiento en buckets |

### BST / AVL (M4–M6)
| ID | Mutación | Qué rompe |
|----|----------|-----------|
| M4 | `MutatedBSTOrderViolation` | Inserción viola propiedad de orden BST |
| M5 | `MutatedBSTSuccessorBug` | Eliminación 2-hijos: sucesor mal vinculado |
| M6 | `MutatedBSTSubtleHeight` | Altura no actualizada tras rotación → desbalance silencioso |

---

## Ejemplos Prácticos

### 1. Auditar idea en lenguaje natural
```bash
ce --target HASH_TABLE \
   --problem "Implementa un mapa clave-valor con TTL por entrada. Entradas expiran y se limpian automáticamente. Debe soportar 10k ops/seg." \
   --provider ollama --model qwen2.5-coder:14b --verbose
```

### 2. Auditar tu implementación existente
```bash
comandoestelar --target BST --code-file ./mis_algoritmos/mi_bst.py --verbose
```

### 3. Mutante concreto con contexto
```bash
ce --target HASH_TABLE --mutant M2 \
   --problem "Tabla hash con resize al 75% de carga" \
   --provider ollama --model qwen2.5-coder:14b
```

### 4. Suite completa (CI/CD)
```bash
ce --full --provider ollama --model qwen2.5-coder:14b --coverage-profile standard
```

### 5. Solo determinista (sin LLM)
```bash
ce --target HASH_TABLE --mutant M1 --no-hybrid --verbose
```

### 6. Reproducible (seed fijo)
```bash
ce --full --seed 42 --provider ollama --model qwen2.5-coder:14b
```

---

## Salida y Artefactos

Por defecto imprime reporte en consola. Los artefactos completos se guardan en:

```
report/
├── enhanced_audit_<run_id>.json      # Reporte completo (Pydantic)
├── enhanced_audit_<run_id>.md        # Narrativa legible
├── certificates/                     # HashCertificate / BSTCertificate
│   ├── hash_cert_<mutant>.json
│   └── bst_cert_<mutant>.json
└── logs/                             # Logs estructurados (JSONL)
```

Con `--verbose` ves el bucle GEE paso a paso:
```
[GEN] Hipótesis 1/3: MutantM1_RehashLoss
[EXE] Ejecutando contra MutatedHashTableRehashLoss...
[EVAL] Certificado: REFUTED (violaciones: rehash_loss, size_mismatch)
[GEN] Hipótesis 2/3: ...
```

---

## Variables de Entorno

| Variable | Efecto |
|----------|--------|
| `OLLAMA_HOST` | Host Ollama (default: http://localhost:11434) |
| `OMNIROUTE_URL` | Endpoint OmniRoute |
| `AUDIT_LOG_LEVEL` | Nivel log: DEBUG, INFO, WARNING (default: INFO) |

---

## Códigos de Salida

| Código | Significado |
|--------|-------------|
| 0 | Éxito (auditoría completada) |
| 1 | Error de argumentos / target inválido |
| 2 | Fallo LLM sin fallback habilitado |
| 3 | Violación de seguridad (prompt injection detectada) |
| 130 | Interrumpido (Ctrl+C) |

---

## Integración Programática

```python
from audit_runner_enhanced import run_enhanced_audit, run_full_enhanced_audit
from agent.schemas.hypothesis import AlgorithmTarget
from agent.llm.config import LLMConfig, ProviderType

# Auditoría single
report = await run_enhanced_audit(
    target=AlgorithmTarget.HASH_TABLE,
    problem_statement="Cache LRU con hash table...",
    llm_config=LLMConfig(provider=ProviderType.OLLAMA, default_model="qwen2.5-coder:14b"),
    enable_hybrid=True,
)

# Suite completa
results = await run_full_enhanced_audit(
    target_filter=AlgorithmTarget.BST,
    llm_config=LLMConfig(...),
)
```

---

## Troubleshooting

| Problema | Solución |
|----------|----------|
| `ModuleNotFoundError: audit_runner_enhanced` | `pip install -e .` desde raíz del repo |
| `playwright` errors en tests | `playwright install chromium` |
| Ollama connection refused | `ollama serve` y verificar `OLLAMA_HOST` |
| Timeout LLM | Aumentar `--timeout 300` o usar modelo más pequeño |
| Memoria OOM | Reducir `--coverage-profile legacy` o batch size |