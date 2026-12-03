"""
Generador de Gráficas de Rendimiento y Análisis Estadístico.
Lee experiments/data/benchmark_results.json y genera figuras con mediana e IQR
para inserción, búsqueda y métricas estructurales.
"""
import os
import json
import matplotlib.pyplot as plt

def generate_plots(data_path: str = "experiments/data/benchmark_results.json", output_dir: str = "experiments/plots"):
    os.makedirs(output_dir, exist_ok=True)

    with open(data_path, "r", encoding="utf-8") as f:
        records = json.load(f)

    # Configuración de estilo visual limpio
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "grid.linestyle": "--",
        "lines.linewidth": 2,
        "figure.autolayout": True
    })

    # 1. Gráfica de Inserción: Caso Aleatorio vs Caso Adversario
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    # Subgráfico 1: Caso Aleatorio Uniforme
    rand_ht = [r for r in records if r["structure"] == "HashTable" and r["family"] == "uniform_random"]
    rand_bst = [r for r in records if r["structure"] == "BST" and r["family"] == "uniform_random"]

    n_vals = [r["n"] for r in rand_ht]
    ht_insert_med = [r["insert"]["median_ms"] for r in rand_ht]
    ht_insert_iqr = [r["insert"]["iqr_ms"] for r in rand_ht]
    bst_insert_med = [r["insert"]["median_ms"] for r in rand_bst]
    bst_insert_iqr = [r["insert"]["iqr_ms"] for r in rand_bst]

    ax1.errorbar(n_vals, ht_insert_med, yerr=ht_insert_iqr, fmt="-o", color="#2563eb", label="Chaining Hash Table (Mediana ± IQR)", capsize=4)
    ax1.errorbar(n_vals, bst_insert_med, yerr=bst_insert_iqr, fmt="-s", color="#16a34a", label="Binary Search Tree (Mediana ± IQR)", capsize=4)
    ax1.set_title("Caso Promedio: Inserción Uniforme Aleatoria", fontweight="bold")
    ax1.set_xlabel("Número de Elementos (N)")
    ax1.set_ylabel("Tiempo Total (ms)")
    ax1.legend()

    # Subgráfico 2: Caso Adversario (Claves Ordenadas)
    adv_ht = [r for r in records if r["structure"] == "HashTable" and r["family"] == "sorted_adversarial_bst"]
    adv_bst = [r for r in records if r["structure"] == "BST" and r["family"] == "sorted_adversarial_bst"]

    ax2.plot(n_vals, [r["insert"]["median_ms"] for r in adv_ht], "-o", color="#2563eb", label="Chaining Hash Table (O(N))")
    ax2.plot(n_vals, [r["insert"]["median_ms"] for r in adv_bst], "-^", color="#dc2626", label="BST Degenerado (O(N²))")
    ax2.set_title("Caso Adversario: Inserción Ordenada 1..N", fontweight="bold")
    ax2.set_xlabel("Número de Elementos (N)")
    ax2.set_ylabel("Tiempo Total (ms)")
    ax2.legend()

    plot1_path = os.path.join(output_dir, "comparativa_insercion.png")
    fig.savefig(plot1_path, dpi=300)
    plt.close(fig)
    print(f"Gráfica guardada: {plot1_path}")

    # 2. Gráfica de Búsqueda: Hit vs Miss
    fig2, ax = plt.subplots(figsize=(8, 5))
    ax.plot(n_vals, [r["search_hit"]["median_ms"] for r in rand_ht], "-o", color="#2563eb", label="Hash Table: Search Hit")
    ax.plot(n_vals, [r["search_miss"]["median_ms"] for r in rand_ht], "--o", color="#60a5fa", label="Hash Table: Search Miss")
    ax.plot(n_vals, [r["search_hit"]["median_ms"] for r in rand_bst], "-s", color="#16a34a", label="BST: Search Hit")
    ax.plot(n_vals, [r["search_miss"]["median_ms"] for r in rand_bst], "--s", color="#86efac", label="BST: Search Miss")

    ax.set_title("Rendimiento de Búsqueda: Hit vs Miss (100 consultas)", fontweight="bold")
    ax.set_xlabel("Tamaño del Conjunto de Datos (N)")
    ax.set_ylabel("Tiempo (ms)")
    ax.legend()

    plot2_path = os.path.join(output_dir, "comparativa_busqueda.png")
    fig2.savefig(plot2_path, dpi=300)
    plt.close(fig2)
    print(f"Gráfica guardada: {plot2_path}")

    # 3. Métricas Estructurales: Altura del BST y Factor de Carga
    fig3, (ax_h, ax_lf) = plt.subplots(1, 2, figsize=(14, 5))

    # Altura BST
    bst_heights_rand = [r["structural_metric_mean"] for r in rand_bst]
    bst_heights_adv = [r["structural_metric_mean"] for r in adv_bst]

    ax_h.plot(n_vals, bst_heights_rand, "-s", color="#16a34a", label="BST Aleatorio (h ≈ 2·ln N)")
    ax_h.plot(n_vals, bst_heights_adv, "-^", color="#dc2626", label="BST Degenerado (h = N)")
    ax_h.set_title("Evolución de la Altura del BST", fontweight="bold")
    ax_h.set_xlabel("Número de Nodos (N)")
    ax_h.set_ylabel("Altura del Árbol (h)")
    ax_h.legend()

    # Factor de carga Hash
    ht_lf_rand = [r["structural_metric_mean"] for r in rand_ht]
    ax_lf.plot(n_vals, ht_lf_rand, "-o", color="#2563eb", label="Factor de Carga Observado (α)")
    ax_lf.axhline(0.75, color="#dc2626", linestyle=":", label="Umbral Máximo de Rehash (α_max = 0.75)")
    ax_lf.set_title("Control del Factor de Carga en Tabla Hash", fontweight="bold")
    ax_lf.set_xlabel("Número de Claves (N)")
    ax_lf.set_ylabel("Factor de Carga (α = size / capacity)")
    ax_lf.set_ylim(0, 1.0)
    ax_lf.legend()

    plot3_path = os.path.join(output_dir, "metricas_estructurales.png")
    fig3.savefig(plot3_path, dpi=300)
    plt.close(fig3)
    print(f"Gráfica guardada: {plot3_path}")


if __name__ == "__main__":
    generate_plots()
