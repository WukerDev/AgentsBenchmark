from __future__ import annotations
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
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
    "figure.titlesize": 15,
    "figure.titleweight": "bold",
})


class BenchmarkVisualizer:
    CATEGORY_ACRONYMS = {
        "appsec": "AppSec",
        "rag": "RAG",
        "osint": "OSINT",
    }

    H2_SHORT_LABELS = {
        "solo_react": "Solo ReAct\n(1 próba)",
        "solo_reflexion": "Solo Reflexion\n(samokrytyka)",
        "solo_best_of_3": "Solo Best-of-3\n(T = 0,7)",
        "multi_agent_swarm": "Multi-Agent Swarm\n(10 ról)",
    }

    H3_SHORT_LABELS = {
        "full_swarm": "Pełny Rój\n(10 ról)",
        "no_fact_checker": "Bez Fact-Checkera\ni Security",
        "no_devil": "Bez Devil's\nAdvocate",
        "no_coder_qa": "Bez Programisty i QA\n(Czysty Rozum)",
        "minimal_triad": "Minimalna Triada\n(3 agentów)",
    }

    @classmethod
    def generate_all_plots(
        cls,
        df: pd.DataFrame,
        output_dir: Path,
        show: bool = False,
        h2_df: pd.DataFrame | None = None,
        h3_df: pd.DataFrame | None = None,
    ):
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

        if h2_df is not None and not h2_df.empty:
            cls.plot_h2_baselines(h2_df, output_dir / "hipoteza_h2_baselines.png")
        if h3_df is not None and not h3_df.empty:
            cls.plot_h3_ablation(h3_df, output_dir / "hipoteza_h3_ablacja.png")

        if show:
            plt.show()

    @classmethod
    def plot_overview_dashboard(cls, df: pd.DataFrame, save_path: Path):
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle("Podsumowanie badania: Solo ReAct vs Multi-Agent Swarm", fontsize=15)

        solo_mean = float(df["score_solo"].mean())
        multi_mean = float(df["score_multi_final"].mean())
        ax = axes[0, 0]
        bars = ax.bar(["Solo (ReAct)", "Multi-Agent Swarm"], [solo_mean, multi_mean], color=["#64748B", "#10B981"], width=0.5)
        ax.set_title("Średni wynik punktowy (0–100)")
        ax.set_ylim(0, 110)
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2.0, height + 2.0, cls.format_pl(height, 1), ha="center", va="bottom", fontweight="bold")

        ax2 = axes[0, 1]
        solo_gen = float(df["solo_generation_time"].mean()) if "solo_generation_time" in df else 0.0
        multi_gen = float(df["multi_generation_time"].mean()) if "multi_generation_time" in df else 0.0
        solo_tool = float(df["solo_tool_time"].mean()) if "solo_tool_time" in df else 0.0
        multi_tool = float(df["multi_tool_time"].mean()) if "multi_tool_time" in df else 0.0
        totals = [solo_gen + solo_tool, multi_gen + multi_tool]
        max_time = max(totals) if max(totals) > 0 else 10.0

        ax2.bar(["Solo", "Multi-Agent"], [solo_gen, multi_gen], label="Inferencja LLM (s)", color="#3B82F6", width=0.5)
        ax2.bar(["Solo", "Multi-Agent"], [solo_tool, multi_tool], bottom=[solo_gen, multi_gen], label="Narzędzia (I/O, Python) (s)", color="#EF4444", width=0.5)
        ax2.set_title("Średni czas odpowiedzi: inferencja vs narzędzia")
        ax2.set_ylabel("Sekundy (s)")
        ax2.set_ylim(0, max_time * 1.18)
        for idx, total in enumerate(totals):
            ax2.text(idx, total + max_time * 0.025, f"{cls.format_pl(total, 1)} s", ha="center", va="bottom", fontweight="bold")
        ax2.legend(loc="upper left", framealpha=0.92)

        ax3 = axes[1, 0]
        solo_cost = float(df["solo_cost_usd"].mean()) if "solo_cost_usd" in df else 0.0
        multi_cost = float(df["multi_cost_usd"].mean()) if "multi_cost_usd" in df else 0.0
        max_cost = max(solo_cost, multi_cost, 0.001)
        bars3 = ax3.bar(["Solo", "Multi-Agent"], [solo_cost, multi_cost], color=["#64748B", "#F59E0B"], width=0.5)
        ax3.set_title("Średni koszt ekwiwalentny (USD)")
        ax3.set_ylabel("USD")
        ax3.set_ylim(0, max_cost * 1.18)
        ax3.yaxis.set_major_formatter(FuncFormatter(lambda value, pos: cls.format_pl(value, 3)))
        for bar in bars3:
            height = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width() / 2.0, height + max_cost * 0.025, f"${cls.format_pl(height, 4)}", ha="center", va="bottom", fontweight="bold")

        ax4 = axes[1, 1]
        solo_tok = float(df["solo_tokens"].mean()) if "solo_tokens" in df else 1.0
        multi_tok = float(df["multi_tokens"].mean()) if "multi_tokens" in df else 1.0
        eff_solo = (solo_mean / (solo_tok / 1000.0)) if solo_tok > 0 else 0.0
        eff_multi = (multi_mean / (multi_tok / 1000.0)) if multi_tok > 0 else 0.0
        max_eff = max(eff_solo, eff_multi, 1.0)

        bars4 = ax4.bar(["Solo", "Multi-Agent"], [eff_solo, eff_multi], color=["#64748B", "#8B5CF6"], width=0.5)
        ax4.set_title("Efektywność tokenowa (punkty / 1k tokenów)")
        ax4.set_ylabel("Pkt / 1k tok.")
        ax4.set_ylim(0, max_eff * 1.18)
        for bar in bars4:
            height = bar.get_height()
            ax4.text(bar.get_x() + bar.get_width() / 2.0, height + max_eff * 0.025, cls.format_pl(height, 2), ha="center", va="bottom", fontweight="bold")

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_difficulty_scaling(cls, df: pd.DataFrame, save_path: Path):
        if "difficulty" not in df:
            return

        order = [level for level in ["easy", "medium", "hard"] if level in df["difficulty"].unique()]
        if not order:
            return
        grouped = df.groupby("difficulty")[["score_solo", "score_multi_final"]].mean().reindex(order).reset_index()

        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        positions = np.arange(len(grouped))
        width = 0.35

        bars_solo = ax.bar(positions - width / 2, grouped["score_solo"], width, label="Solo ReAct", color="#64748B")
        bars_multi = ax.bar(positions + width / 2, grouped["score_multi_final"], width, label="Multi-Agent Swarm", color="#10B981")

        ax.set_title(r"Skalowanie skuteczności według poziomu trudności (weryfikacja $H_1$)")
        ax.set_ylabel("Średni wynik punktowy (0–100)")
        ax.set_xticks(positions)
        ax.set_xticklabels([level.capitalize() for level in grouped["difficulty"]])
        ax.set_ylim(0, 118)
        ax.legend(loc="upper left", ncol=2, framealpha=0.92)

        for bar in list(bars_solo) + list(bars_multi):
            height = bar.get_height()
            if not np.isnan(height):
                ax.text(bar.get_x() + bar.get_width() / 2.0, height + 1.5, cls.format_pl(height, 1), ha="center", va="bottom", fontsize=9, fontweight="bold")

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_turn_evolution(cls, df: pd.DataFrame, save_path: Path):
        if "score_multi_5" not in df or "score_multi_10" not in df:
            return

        fig, ax = plt.subplots(figsize=(8.5, 5.2))
        stages = ["Solo ReAct", "Multi Tura 5", "Multi Tura 10", "Multi Finał"]
        vals = [
            float(df["score_solo"].mean()),
            float(df["score_multi_5"].mean()),
            float(df["score_multi_10"].mean()),
            float(df["score_multi_final"].mean()),
        ]

        ax.plot(stages, vals, marker="o", markersize=9, linewidth=2.8, color="#2563EB")
        ax.fill_between(range(len(stages)), vals, alpha=0.12, color="#2563EB")
        ax.set_title("Dynamika jakości odpowiedzi i samokorekta w czasie dyskusji")
        ax.set_ylabel("Średni wynik punktowy (0–100)")
        ax.set_ylim(0, 110)

        for idx, value in enumerate(vals):
            ax.annotate(cls.format_pl(value, 1), (stages[idx], value + 2.8), ha="center", fontweight="bold")

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_category_comparison(cls, df: pd.DataFrame, save_path: Path):
        if "category" not in df:
            return

        cat_grouped = df.groupby("category")[["score_solo", "score_multi_final"]].mean().reset_index()
        fig, ax = plt.subplots(figsize=(12, 6.2))

        positions = np.arange(len(cat_grouped))
        width = 0.36

        ax.bar(positions - width / 2, cat_grouped["score_solo"], width, label="Solo ReAct", color="#64748B")
        ax.bar(positions + width / 2, cat_grouped["score_multi_final"], width, label="Multi-Agent Swarm", color="#10B981")

        ax.set_title("Skuteczność rozwiązywania według dziedziny zadań badawczych")
        ax.set_ylabel("Średni wynik punktowy (0–100)")
        ax.set_xticks(positions)
        ax.set_xticklabels([cls.format_category_label(cat) for cat in cat_grouped["category"]], rotation=28, ha="right", fontsize=9)
        ax.set_ylim(0, 114)
        ax.legend(loc="upper center", ncol=2, framealpha=0.92)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_pareto_cost_score(cls, df: pd.DataFrame, save_path: Path):
        fig, ax = plt.subplots(figsize=(8.8, 6))

        if not df.empty and "solo_cost_usd" in df and "multi_cost_usd" in df:
            ax.scatter(
                df["solo_cost_usd"],
                df["score_solo"],
                color="#64748B",
                alpha=0.7,
                s=65,
                label="Solo ReAct (zadania)",
                edgecolors="black",
                linewidths=0.5,
            )
            ax.scatter(
                df["multi_cost_usd"],
                df["score_multi_final"],
                color="#10B981",
                alpha=0.75,
                s=75,
                label="Multi-Agent Swarm (zadania)",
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
                label=f"Średnia Solo (${cls.format_pl(solo_c_mean, 4)}; {cls.format_pl(solo_s_mean, 1)} pkt)",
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
                label=f"Średnia Swarm (${cls.format_pl(multi_c_mean, 4)}; {cls.format_pl(multi_s_mean, 1)} pkt)",
                edgecolors="white",
                linewidths=1.5,
                zorder=5,
            )

        ax.set_title("Analiza koszt–efekt: jakość predykcji względem kosztu ekwiwalentnego", fontsize=12, fontweight="bold")
        ax.set_xlabel("Szacowany koszt ekwiwalentny zadania (USD)", fontsize=10)
        ax.set_ylabel("Wynik punktowy (0–100)", fontsize=10)
        ax.set_ylim(-2, 108)
        ax.set_xlim(left=-0.002)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, pos: cls.format_pl(max(value, 0.0), 2)))
        ax.grid(True, linestyle="--", alpha=0.45)
        ax.legend(loc="lower right", framealpha=0.92)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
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

        angles = [idx / float(n_cats) * 2 * np.pi for idx in range(n_cats)]
        angles += angles[:1]

        solo_vals = cat_grouped["score_solo"].tolist()
        solo_vals += solo_vals[:1]

        multi_vals = cat_grouped["score_multi_final"].tolist()
        multi_vals += multi_vals[:1]

        fig, ax = plt.subplots(figsize=(9.6, 8.6), subplot_kw=dict(polar=True))

        ax.set_theta_offset(np.pi / 2)
        ax.set_theta_direction(-1)

        labels = [cls.format_category_label(cat) for cat in categories]
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels, fontsize=9)
        ax.tick_params(axis="x", pad=22)

        ax.set_rlabel_position(0)
        ax.set_ylim(0, 100)
        ax.set_yticks([20, 40, 60, 80, 100])
        ax.set_yticklabels(["20", "40", "60", "80", "100"], color="grey", size=8)

        ax.plot(angles, solo_vals, linewidth=2, linestyle="solid", label="Solo ReAct", color="#64748B")
        ax.fill(angles, solo_vals, "#64748B", alpha=0.15)

        ax.plot(angles, multi_vals, linewidth=2.2, linestyle="solid", label="Multi-Agent Swarm", color="#10B981")
        ax.fill(angles, multi_vals, "#10B981", alpha=0.25)

        ax.set_title("Profil kompetencji domenowych: Solo ReAct vs Multi-Agent Swarm", y=1.12, fontsize=13, fontweight="bold")
        ax.legend(loc="upper right", bbox_to_anchor=(1.26, 1.12), framealpha=0.92)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight", pad_inches=0.25)
        plt.close(fig)

    @classmethod
    def plot_swarm_transition_matrix(cls, df: pd.DataFrame, save_path: Path):
        graph = compute_swarm_graph_analytics(df)
        labels = graph.get("matrix_labels", [])
        probs = graph.get("matrix_probs", [])
        if not labels or not probs:
            return

        mat = np.array(probs, dtype=float)
        fig, ax = plt.subplots(figsize=(9.8, 7.8))
        sns.heatmap(
            mat,
            annot=True,
            fmt=".2f",
            cmap="YlGnBu",
            xticklabels=labels,
            yticklabels=labels,
            vmin=0.0,
            vmax=1.0,
            cbar_kws={"label": r"Prawdopodobieństwo przejścia $P(v_{t+1} \mid v_t)$"},
            ax=ax,
            linewidths=0.5,
        )
        ax.set_title(r"Empiryczna macierz przejść Markowa grafu kognitywnego $G = (V, E)$", pad=14)
        ax.set_xlabel(r"Agent docelowy ($v_{t+1}$)")
        ax.set_ylabel(r"Agent źródłowy ($v_t$)")
        plt.xticks(rotation=35, ha="right", fontsize=9)
        plt.yticks(rotation=0, fontsize=9)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_distribution_and_cascade(cls, df: pd.DataFrame, save_path: Path):
        if "score_solo" not in df or "score_multi_final" not in df:
            return

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.8))

        solo_s = df["score_solo"].dropna().astype(float).values
        multi_s = df["score_multi_final"].dropna().astype(float).values
        bp = ax1.boxplot(
            [solo_s, multi_s],
            patch_artist=True,
            widths=0.45,
            medianprops=dict(color="#111827", linewidth=2.2),
        )
        ax1.set_xticks([1, 2])
        ax1.set_xticklabels(["Solo ReAct", "Multi-Agent Swarm"])
        colors = ["#94A3B8", "#34D399"]
        for patch, color in zip(bp["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.65)

        rng = np.random.default_rng(2026)
        ax1.scatter(1 + rng.uniform(-0.08, 0.08, len(solo_s)), solo_s, color="#334155", alpha=0.65, s=36, zorder=4)
        ax1.scatter(2 + rng.uniform(-0.08, 0.08, len(multi_s)), multi_s, color="#065F46", alpha=0.65, s=36, zorder=4)
        ax1.set_title("Rozkład wyników i rozrzut międzyzadaniowy")
        ax1.set_ylabel("Wynik punktowy (0–100)")
        ax1.set_ylim(-3, 108)

        cascades = simulate_cascade_routing(df)
        if cascades:
            policy_names = {
                "solo_only": "Solo (100%)",
                "cascade_hard_only": "Kaskada (Hard)",
                "cascade_medium_hard": "Kaskada (Med+Hard)",
                "cascade_two_stage_verifier": "Kaskada (Verifier Gate)",
                "full_swarm": "Swarm (100%)",
            }
            palette = {
                "solo_only": "#64748B",
                "cascade_hard_only": "#3B82F6",
                "cascade_medium_hard": "#8B5CF6",
                "cascade_two_stage_verifier": "#F59E0B",
                "full_swarm": "#10B981",
            }

            pareto_points = cls.compute_pareto_frontier(cascades)
            pareto_x = [point["mean_tokens"] / 1000.0 for point in pareto_points]
            pareto_y = [point["mean_score"] for point in pareto_points]
            ax2.plot(pareto_x, pareto_y, linestyle="--", color="#0F172A", linewidth=1.6, zorder=2, label="Front Pareto")

            scrs = [point["mean_score"] for point in cascades]
            for policy in cascades:
                pid = policy["policy_id"]
                tx = policy["mean_tokens"] / 1000.0
                sy = policy["mean_score"]
                label = policy_names.get(pid, pid)
                color = palette.get(pid, "#334155")
                ax2.scatter(tx, sy, s=135, color=color, edgecolors="black", linewidths=0.8, zorder=4, label=f"{label}: {cls.format_pl(sy, 2)} pkt")
                ax2.annotate(cls.format_pl(sy, 1), (tx, sy + 1.5), ha="center", fontsize=8.5, fontweight="bold")

            ax2.set_title("Symulacja architektury kaskadowej (front Pareto)")
            ax2.set_xlabel("Średnie zużycie tokenów na zadanie (tys. tokenów)")
            ax2.set_ylabel("Średni wynik punktowy (0–100)")
            ax2.set_ylim(max(0, min(scrs) - 12), 106)
            ax2.legend(loc="lower right", fontsize=8.5, framealpha=0.92)

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_h2_baselines(cls, h2_df: pd.DataFrame, save_path: Path):
        if h2_df.empty:
            return

        fig, ax = plt.subplots(figsize=(9.5, 5.5))
        labels = [cls.H2_SHORT_LABELS.get(row["id"], row["name"]) for _, row in h2_df.iterrows()]
        scores = h2_df["mean_score"].astype(float).tolist()
        tokens = h2_df["mean_tokens"].astype(float).tolist()
        colors = ["#64748B", "#3B82F6", "#8B5CF6", "#10B981"]

        bars = ax.bar(labels, scores, color=colors[:len(scores)], width=0.52)
        ax.set_title(r"Weryfikacja hipotezy $H_2$: porównanie z wariantami jednoagentowymi ($N = 35$)")
        ax.set_ylabel("Średni wynik punktowy (0–100)")
        ax.set_ylim(0, 114)

        for bar, score, tok in zip(bars, scores, tokens):
            tok_str = f"{int(round(tok)):,}".replace(",", " ")
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                score + 1.8,
                f"{cls.format_pl(score, 1)} pkt\n({tok_str} tok.)",
                ha="center",
                va="bottom",
                fontsize=9,
                fontweight="bold",
            )

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @classmethod
    def plot_h3_ablation(cls, h3_df: pd.DataFrame, save_path: Path):
        if h3_df.empty:
            return

        sorted_df = h3_df.sort_values("mean_score", ascending=False).reset_index(drop=True)
        fig, ax = plt.subplots(figsize=(10.5, 5.8))

        labels = [cls.H3_SHORT_LABELS.get(row["variant_id"], row["name"]) for _, row in sorted_df.iterrows()]
        scores = sorted_df["mean_score"].astype(float).tolist()
        deltas = sorted_df["delta_vs_full_swarm"].astype(float).tolist()
        colors = ["#10B981" if row["variant_id"] == "full_swarm" else "#F59E0B" for _, row in sorted_df.iterrows()]

        bars = ax.bar(labels, scores, color=colors, width=0.52)
        ax.set_title(r"Weryfikacja hipotezy $H_3$: wpływ ablacji ról kognitywnych ($N_{\mathrm{abl}} = 10$)")
        ax.set_ylabel("Średni wynik punktowy (0–100)")
        ax.set_ylim(0, 114)
        ax.tick_params(axis="x", labelsize=9.5)

        for bar, score, delta, variant_id in zip(bars, scores, deltas, sorted_df["variant_id"]):
            sub_label = "Ref." if variant_id == "full_swarm" else f"({cls.format_pl(delta, 1)} pkt)"
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                score + 1.8,
                f"{cls.format_pl(score, 1)}\n{sub_label}",
                ha="center",
                va="bottom",
                fontsize=9,
                fontweight="bold",
            )

        plt.tight_layout()
        fig.savefig(save_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

    @staticmethod
    def compute_pareto_frontier(cascades: list[dict]) -> list[dict]:
        sorted_policies = sorted(cascades, key=lambda policy: policy["mean_tokens"])
        frontier = []
        best_score = -float("inf")
        for policy in sorted_policies:
            if policy["mean_score"] > best_score:
                frontier.append(policy)
                best_score = policy["mean_score"]
        return frontier

    @classmethod
    def format_category_label(cls, category: str) -> str:
        parts = category.split("_")
        formatted = [cls.CATEGORY_ACRONYMS.get(part.lower(), part.capitalize()) for part in parts]
        return " ".join(formatted)

    @staticmethod
    def format_pl(value: float, decimals: int = 1) -> str:
        return f"{value:.{decimals}f}".replace(".", ",")