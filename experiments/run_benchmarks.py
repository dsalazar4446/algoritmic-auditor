"""
Módulo de Experimentación y Benchmarks de Rendimiento.
Evalúa ChainingHashTable y BinarySearchTree con familias de datos:
1. Aleatoria uniforme (caso promedio).
2. Ordenada (adversaria para BST: degeneración en lista lineal O(n)).
3. Colisiones masivas (adversaria para Tabla Hash: degradación a O(n)).
Calcula mediana y rango intercuartílico (IQR) sobre múltiples repeticiones.
"""
import os
import sys
import csv
import json
import time
import random
import statistics
from typing import Dict, Any, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))

from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree


def generate_workload(family: str, n: int, seed: int = 42) -> List[int]:
    """Genera secuencias de claves según la familia de datos solicitada."""
    random.seed(seed)
    if family == "uniform_random":
        return random.sample(range(1, n * 20), n)
    elif family == "sorted_adversarial_bst":
        # Inserción estrictamente ordenada: provoca degeneración a cadena lineal en BST
        return list(range(1, n + 1))
    elif family == "collision_adversarial_hash":
        # Claves que colisionan con el módulo de capacidad inicial (m=16)
        return [i * 16 for i in range(1, n + 1)]
    else:
        raise ValueError(f"Familia desconocida: {family}")


def measure_operation(op_func, *args) -> float:
    """Mide el tiempo de ejecución en milisegundos de una operación."""
    start = time.perf_counter()
    op_func(*args)
    return (time.perf_counter() - start) * 1000.0


def benchmark_structure(struct_type: str, family: str, n: int, repetitions: int = 5) -> Dict[str, Any]:
    """Ejecuta mediciones repetidas para una estructura, familia y tamaño n."""
    insert_times = []
    search_hit_times = []
    search_miss_times = []
    delete_times = []
    structural_metric = []  # Altura para BST, Factor de carga para Hash

    for rep in range(repetitions):
        seed = 1000 + rep * 17
        keys = generate_workload(family, n, seed)
        search_keys = keys[: min(100, n)]
        miss_keys = [-(i + 99999) for i in range(min(100, n))]
        delete_keys = keys[: min(100, n)]

        if struct_type == "HashTable":
            instance = ChainingHashTable(initial_capacity=16, max_load_factor=0.75)

            # Inserción
            t_ins = measure_operation(lambda: [instance.put(k, f"v_{k}") for k in keys])
            insert_times.append(t_ins)
            structural_metric.append(instance.load_factor)

            # Búsqueda exitosa (hit)
            t_hit = measure_operation(lambda: [instance.get(k) for k in search_keys])
            search_hit_times.append(t_hit)

            # Búsqueda fallida (miss)
            def do_miss():
                for k in miss_keys:
                    try:
                        instance.get(k)
                    except KeyError:
                        pass
            t_miss = measure_operation(do_miss)
            search_miss_times.append(t_miss)

            # Eliminación
            t_del = measure_operation(lambda: [instance.delete(k) for k in delete_keys])
            delete_times.append(t_del)

        elif struct_type == "BST":
            instance = BinarySearchTree()

            # Inserción
            t_ins = measure_operation(lambda: [instance.insert(k) for k in keys])
            insert_times.append(t_ins)
            structural_metric.append(instance.height())

            # Búsqueda exitosa (hit)
            t_hit = measure_operation(lambda: [instance.contains(k) for k in search_keys])
            search_hit_times.append(t_hit)

            # Búsqueda fallida (miss)
            t_miss = measure_operation(lambda: [instance.contains(k) for k in miss_keys])
            search_miss_times.append(t_miss)

            # Eliminación
            t_del = measure_operation(lambda: [instance.delete(k) for k in delete_keys])
            delete_times.append(t_del)

    def calc_stats(times: List[float]) -> Dict[str, float]:
        sorted_t = sorted(times)
        median_val = statistics.median(sorted_t)
        q1 = sorted_t[len(sorted_t) // 4]
        q3 = sorted_t[(3 * len(sorted_t)) // 4]
        return {
            "median_ms": round(median_val, 4),
            "q1_ms": round(q1, 4),
            "q3_ms": round(q3, 4),
            "iqr_ms": round(q3 - q1, 4),
            "mean_ms": round(statistics.mean(sorted_t), 4),
            "stdev_ms": round(statistics.stdev(sorted_t) if len(sorted_t) > 1 else 0.0, 4)
        }

    return {
        "structure": struct_type,
        "family": family,
        "n": n,
        "insert": calc_stats(insert_times),
        "search_hit": calc_stats(search_hit_times),
        "search_miss": calc_stats(search_miss_times),
        "delete": calc_stats(delete_times),
        "structural_metric_mean": round(statistics.mean(structural_metric), 2)
    }


def run_all_benchmarks(output_dir: str = "experiments/data") -> str:
    """Ejecuta la matriz completa de experimentos y persiste los resultados."""
    os.makedirs(output_dir, exist_ok=True)
    sizes = [100, 500, 1000, 2000, 4000]
    families = ["uniform_random", "sorted_adversarial_bst", "collision_adversarial_hash"]
    structures = ["HashTable", "BST"]

    results = []
    print(f"Iniciando benchmarks con N={sizes} en {len(families)} familias...")

    for family in families:
        for struct in structures:
            for n in sizes:
                res = benchmark_structure(struct, family, n, repetitions=5)
                results.append(res)
                print(f"[{struct:9s}] {family:26s} N={n:4d} -> Insert: {res['insert']['median_ms']:.3f}ms (IQR: {res['insert']['iqr_ms']:.3f})")

    # Guardar JSON
    json_path = os.path.join(output_dir, "benchmark_results.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # Guardar CSV consolidado
    csv_path = os.path.join(output_dir, "benchmark_results.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "structure", "family", "n",
            "insert_median_ms", "insert_iqr_ms",
            "search_hit_median_ms", "search_hit_iqr_ms",
            "search_miss_median_ms", "search_miss_iqr_ms",
            "delete_median_ms", "delete_iqr_ms",
            "structural_metric"
        ])
        for r in results:
            writer.writerow([
                r["structure"], r["family"], r["n"],
                r["insert"]["median_ms"], r["insert"]["iqr_ms"],
                r["search_hit"]["median_ms"], r["search_hit"]["iqr_ms"],
                r["search_miss"]["median_ms"], r["search_miss"]["iqr_ms"],
                r["delete"]["median_ms"], r["delete"]["iqr_ms"],
                r["structural_metric_mean"]
            ])

    print(f"Resultados guardados en {json_path} y {csv_path}")
    return json_path


if __name__ == "__main__":
    run_all_benchmarks()
