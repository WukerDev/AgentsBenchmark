from __future__ import annotations
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np

from src.evaluation.swarm_analytics import compute_swarm_graph_analytics, simulate_cascade_routing

plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "figure.titlesize": 16,
    "figure.titleweight": "bold",
})


class BenchmarkVisualizer:
    @classmethod
    def generate_all_plots(cls, df: pd.DataFrame, output_dir: Path, show: bool = False):
        if df.empty:
            return
        output_dir.mkdir(parents=True, exist_ok=True)

        cls.plot_overview_dashboard(df, output_dir / "dashboard_porownawczy.png")
        cls.plot_category_comparison(df, output_dir / "kategorie_porownanie.png")
        cls.plot_difficulty_scaling(df, output_dir / "trudnosc_skalowanie.png")
        cls.plot_turn_evolution(df, output_dir / "ewolucja_tur.png")
        cls.plot_pareto_cost_score(df, output_dir / "pareto_koszt_wynik.png")
        cls.plot_radar_competencies(df, output_dir / "radar_kompetencji.png")
        cls.plot_swarm_transition_matrix(df, output_dir / "macierz_przejsc_roju.png")
        cls.plot_distribution_and_cascade(df, output_dir / "rozklad_wynikow_i_kaskada.png")

        if show:
            plt.show()

    @classmethod
    def plot_overview_dashboard(cls, df: pd.DataFrame, save_path: Path):
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle("Podsumowanie Badania Magisterskiego: Solo ReAct vs Multi-Agent Swarm", fontsize=15)

        solo_mean = df["score_solo"].mean()
        multi_mean = df["score_multi_final"].mean()
        ax = axes[0, 0]
        bars = ax.bar(["Solo (ReAct)", "Multi-Agent Swarm"], [solo_mean, multi_mean], color=["#64748B", "#10B981"], width=0.5)
        ax.set_title("Średni Wynik Punktowy (0-100)")
        ax.set_ylim(0, 108)
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2.0, h + 2, f"{h:.1f}", ha="center", va="bottom", fontweight="bold")

        ax2 = axes[0, 1]
        solo_gen = df["solo_generation_time"].mean() if "solo_generation_time" in df else 0
        multi_gen = df["multi_generation_time"].mean() if "multi_generation_time" in df else 0
        solo_tool = df["solo_tool_time"].mean() if "solo_tool_time" in df else 0
        multi_tool = df["multi_tool_time"].mean() if "multi_tool_time" in df else 0

        ax2.bar(["Solo", "Multi-Agent"], [solo_gen, multi_gen], label="Inferencja LLM (s)", color="#3B82F6", width=0.5)
        ax2.bar(["Solo", "Multi-Agent"], [solo_tool, multi_tool], bottom=[solo_gen, multi_gen], label="Narzędzia (I/O, Python) (s)", color="#EF4444", width=0.5)
        ax2.set_title("Średni Czas Odpowiedzi: Inferencja vs Narzędzia")
        ax2.set_ylabel("Sekundy (s)")
        ax2.legend()

        ax3 = axes[1, 0]
        solo_cost = df["solo_cost_usd"].mean() if "solo_cost_usd" in df else 0
        multi_cost = df["multi_cost_usd"].mean() if "multi_cost_usd" in df else 0
        bars3 = ax3.bar(["Solo", "Multi-Agent"], [solo_cost, multi_cost], color=["#64748B", "#F59E0B"], width=0.5)
        ax3.set_title("Średni Koszt Ekwaiwalentny (USD)")
        ax3.set_ylabel("USD")
        for b in bars3:
            h = b.get_height()
            ax3.text(b.get_x() + b.get_width() / 2.0, h + max(multi_cost * 0.02, 0.0001), f"${h:.4f}", ha="center", va="bottom", fontweight="bold")

        ax4 = axes[1, 1]
        solo_tok = df["solo_tokens"].mean() if "solo_tokens" in df else 1
        multi_tok = df["multi_tokens"].mean() if "multi_tokens" in df else 1
        eff_solo = (solo_mean / (solo_tok / 1000.0)) if solo_tok > 0 else 0
        eff_multi = (multi_mean / (multi_tok / 1000.0)) if multi_tok > 0 else 0

        bars4 = ax4.bar(["Solo", "Multi-Agent"], [eff_solo, eff_multi], color=["#64748B", "#8B5CF6"], width=0.5)
        ax4.set_title("Efektywność Tokenowa (Punkty / 1k Tokenów)")
        ax4.set_ylabel("Pkt / 1k Tok")
        for b in bars4:
            h = b.get_height()
            ax4.text(b.get_x() + b.get_width() / 2.0, h + max(eff_solo * 0.02, 0.5), f"{h:.2f}", ha="center", va="bottom", fontweight="bold")

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_difficulty_scaling(cls, df: pd.DataFrame, save_path: Path):
        if "difficulty" not in df:
            return

        order = [d for d in ["easy", "medium", "hard"] if d in df["difficulty"].unique()]
        if not order:
            return
        grouped = df.groupby("difficulty")[["score_solo", "score_multi_final"]].mean().reindex(order).reset_index()

        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        x = np.arange(len(grouped))
        width = 0.35

        b1 = ax.bar(x - width / 2, grouped["score_solo"], width, label="Solo ReAct", color="#64748B")
        b2 = ax.bar(x + width / 2, grouped["score_multi_final"], width, label="Multi-Agent Swarm", color="#10B981")

        ax.set_title("Skalowanie Skuteczności wg Poziomu Trudności (Weryfikacja H1)")
        ax.set_ylabel("Średni Wynik Punktowy (0-100)")
        ax.set_xticks(x)
        ax.set_xticklabels([d.capitalize() for d in grouped["difficulty"]])
        ax.set_ylim(0, 112)
        ax.legend()

        for b in list(b1) + list(b2):
            h = b.get_height()
            if not np.isnan(h):
                ax.text(b.get_x() + b.get_width() / 2.0, h + 1.5, f"{h:.1f}", ha="center", va="bottom", fontsize=9, fontweight="bold")

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_turn_evolution(cls, df: pd.DataFrame, save_path: Path):
        if "score_multi_5" not in df or "score_multi_10" not in df:
            return

        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        stages = ["Solo ReAct", "Multi Tura 5", "Multi Tura 10", "Multi Finał"]
        vals = [
            df["score_solo"].mean(),
            df["score_multi_5"].mean(),
            df["score_multi_10"].mean(),
            df["score_multi_final"].mean(),
        ]

        ax.plot(stages, vals, marker="o", markersize=9, linewidth=2.8, color="#2563EB")
        ax.fill_between(range(len(stages)), vals, alpha=0.12, color="#2563EB")
        ax.set_title("Dynamika Jakości Odpowiedzi i Samo-Korekta w Czasie Dyskusji")
        ax.set_ylabel("Średni Wynik Punktowy (0-100)")
        ax.set_ylim(0, 108)

        for i, v in enumerate(vals):
            ax.annotate(f"{v:.1f}", (stages[i], v + 2.5), ha="center", fontweight="bold")

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_category_comparison(cls, df: pd.DataFrame, save_path: Path):
        if "category" not in df:
            return

        cat_grouped = df.groupby("category")[["score_solo", "score_multi_final"]].mean().reset_index()
        fig, ax = plt.subplots(figsize=(11.5, 6))

        x = np.arange(len(cat_grouped))
        width = 0.36

        ax.bar(x - width / 2, cat_grouped["score_solo"], width, label="Solo ReAct", color="#64748B")
        ax.bar(x + width / 2, cat_grouped["score_multi_final"], width, label="Multi-Agent Swarm", color="#10B981")

        ax.set_title("Skuteczność Rozwiązywania wg Dziedziny Zadań Badawczych")
        ax.set_ylabel("Średni Wynik (0-100)")
        ax.set_xticks(x)
        ax.set_xticklabels([c.replace("_", "\n") for c in cat_grouped["category"]], fontsize=8.5)
        ax.set_ylim(0, 110)
        ax.legend()

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_pareto_cost_score(cls, df: pd.DataFrame, save_path: Path):
        fig, ax = plt.subplots(figsize=(8.5, 6))

        if not df.empty and "solo_cost_usd" in df and "multi_cost_usd" in df:
            ax.scatter(
                df["solo_cost_usd"],
                df["score_solo"],
                color="#64748B",
                alpha=0.7,
                s=65,
                label="Solo ReAct (Zadania)",
                edgecolors="black",
                linewidths=0.5,
            )
            ax.scatter(
                df["multi_cost_usd"],
                df["score_multi_final"],
                color="#10B981",
                alpha=0.75,
                s=75,
                label="Multi-Agent Swarm (Zadania)",
                edgecolors="black",
                linewidths=0.5,
            )

            solo_c_mean = float(df["solo_cost_usd"].mean())
            solo_s_mean = float(df["score_solo"].mean())
            multi_c_mean = float(df["multi_cost_usd"].mean())
            multi_s_mean = float(df["score_multi_final"].mean())

            ax.scatter(
                solo_c_mean,
                solo_s_mean,
                color="#1E293B",
                marker="D",
                s=135,
                label=f"Średnia Solo (${solo_c_mean:.4f}, {solo_s_mean:.1f} pkt)",
                edgecolors="white",
                linewidths=1.5,
                zorder=5,
            )
            ax.scatter(
                multi_c_mean,
                multi_s_mean,
                color="#065F46",
                marker="D",
                s=135,
                label=f"Średnia Swarm (${multi_c_mean:.4f}, {multi_s_mean:.1f} pkt)",
                edgecolors="white",
                linewidths=1.5,
                zorder=5,
            )

        ax.set_title("Analiza Koszt-Efekt (Krzywa Pareto): Jakość vs Koszt Tokenów", fontsize=12, fontweight="bold")
        ax.set_xlabel("Szacowany Koszt Zadania (USD)", fontsize=10)
        ax.set_ylabel("Wynik Punktowy (0-100)", fontsize=10)
        ax.set_ylim(0, 106)
        ax.set_xlim(left=0)
        ax.grid(True, linestyle="--", alpha=0.45)
        ax.legend(loc="lower right", framealpha=0.92)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_radar_competencies(cls, df: pd.DataFrame, save_path: Path):
        if "category" not in df or df.empty:
            return

        cat_grouped = df.groupby("category")[["score_solo", "score_multi_final"]].mean().reset_index()
        categories = list(cat_grouped["category"])
        n_cats = len(categories)
        if n_cats < 3:
            return

        angles = [n / float(n_cats) * 2 * np.pi for n in range(n_cats)]
        angles += angles[:1]

        solo_vals = cat_grouped["score_solo"].tolist()
        solo_vals += solo_vals[:1]

        multi_vals = cat_grouped["score_multi_final"].tolist()
        multi_vals += multi_vals[:1]

        fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))

        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)

        labels = [c.replace("_", " ").title() for c in categories]
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels, fontsize=9)

        ax.set_rlabel_position(0)
        ax.set_ylim(0, 100)
        ax.set_yticks([20, 40, 60, 80, 100])
        ax.set_yticklabels(["20", "40", "60", "80", "100"], color="grey", size=8)

        ax.plot(angles, solo_vals, linewidth=2, linestyle="solid", label="Solo ReAct", color="#64748B")
        ax.fill(angles, solo_vals, "#64748B", alpha=0.15)

        ax.plot(angles, multi_vals, linewidth=2.2, linestyle="solid", label="Multi-Agent Swarm", color="#10B981")
        ax.fill(angles, multi_vals, "#10B981", alpha=0.25)

        ax.set_title("Profil Kompetencji Domenowych: Solo ReAct vs Multi-Agent Swarm", y=1.08, fontsize=13, fontweight="bold")
        ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1))

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_swarm_transition_matrix(cls, df: pd.DataFrame, save_path: Path):
        """
        Publication Heatmap of the Empirical Markov Transition Matrix P(v_{t+1} | v_t)
        for the directed cognitive graph G = (V, E).
        """
        graph = compute_swarm_graph_analytics(df)
        labels = graph.get("matrix_labels", [])
        probs = graph.get("matrix_probs", [])
        if not labels or not probs:
            return

        mat = np.array(probs, dtype=float)
        fig, ax = plt.subplots(figsize=(9.5, 7.5))
        sns.heatmap(
            mat,
            annot=True,
            fmt=".2f",
            cmap="YlGnBu",
            xticklabels=labels,
            yticklabels=labels,
            vmin=0.0,
            vmax=1.0,
            cbar_kws={"label": "Prawdopodobieństwo przejścia P(v_{t+1} | v_t)"},
            ax=ax,
            linewidths=0.5,
        )
        ax.set_title("Empiryczna Macierz Przejść Markowa Grafu Kognitywnego G = (V, E)", pad=14)
        ax.set_xlabel("Agent Docelowy (v_{t+1})")
        ax.set_ylabel("Agent Źródłowy (v_t)")
        plt.xticks(rotation=35, ha="right", fontsize=9)
        plt.yticks(rotation=0, fontsize=9)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)

    @classmethod
    def plot_distribution_and_cascade(cls, df: pd.DataFrame, save_path: Path):
        """
        Two-panel Master's figure:
        Left: Score distribution (Boxplot + individual task points) for Solo vs Multi-Agent.
        Right: Hybrid Adaptive Cascade Architecture frontier (Tokens vs Mean Score).
        """
        if "score_solo" not in df or "score_multi_final" not in df:
            return

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.8))

        # Left panel: Score distributions
        solo_s = df["score_solo"].dropna().astype(float).values
        multi_s = df["score_multi_final"].dropna().astype(float).values
        bp = ax1.boxplot(
            [solo_s, multi_s],
            tick_labels=["Solo ReAct", "Multi-Agent Swarm"],
            patch_artist=True,
            widths=0.45,
            medianprops=dict(color="#111827", linewidth=2.2),
        )
        colors = ["#94A3B8", "#34D399"]
        for patch, color in zip(bp["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.65)

        rng = np.random.default_rng(2026)
        ax1.scatter(1 + rng.uniform(-0.08, 0.08, len(solo_s)), solo_s, color="#334155", alpha=0.65, s=36, zorder=4)
        ax1.scatter(2 + rng.uniform(-0.08, 0.08, len(multi_s)), multi_s, color="#065F46", alpha=0.65, s=36, zorder=4)
        ax1.set_title("Rozkład Wyników i Rozrzut Międzyzadaniowy")
        ax1.set_ylabel("Wynik Punktowy (0-100)")
        ax1.set_ylim(-3, 108)

        # Right panel: Hybrid Cascade Simulation
        cascades = simulate_cascade_routing(df)
        if cascades:
            toks = [c["mean_tokens"] / 1000.0 for c in cascades]
            scrs = [c["mean_score"] for c in cascades]
            short_names = [
                "Solo (100%)",
                "Kaskada (Hard)",
                "Kaskada (Med+Hard)",
                "Kaskada (Verifier)",
                "Swarm (100%)",
            ]
            palette = ["#64748B", "#3B82F6", "#8B5CF6", "#F59E0B", "#10B981"]
            ax2.plot(toks, scrs, linestyle="--", color="#94A3B8", linewidth=1.4, zorder=2)
            for idx, (tx, sy) in enumerate(zip(toks, scrs)):
                lbl = short_names[idx] if idx < len(short_names) else cascades[idx]["policy_id"]
                clr = palette[idx % len(palette)]
                ax2.scatter(tx, sy, s=130, color=clr, edgecolors="black", linewidths=0.8, zorder=4, label=f"{lbl}: {sy:.1f} pkt")
                ax2.annotate(f"{sy:.1f}", (tx, sy + 1.4), ha="center", fontsize=8.5, fontweight="bold")

            ax2.set_title("Symulacja Architektury Kaskadowej (Jakość vs Budżet Tokenów)")
            ax2.set_xlabel("Średnie Zużycie Tokenów na Zadanie (tys. tokenów)")
            ax2.set_ylabel("Średni Wynik Punktowy (0-100)")
            ax2.set_ylim(max(0, min(scrs) - 12), 106)
            ax2.legend(loc="lower right", fontsize=8.5, framealpha=0.92)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300)
        plt.close(fig)
