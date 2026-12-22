from __future__ import annotations
import sys
import subprocess
from typing import Optional
import typer
import pandas as pd
from rich.console import Console
from rich.table import Table
from rich import box

from src.runner import BenchmarkRunner
from src.config import config, BASE_DIR
from src.evaluation.statistics import compute_benchmark_statistics
from src.evaluation.swarm_analytics import simulate_cascade_routing, audit_dataset_and_calibration
from src.storage.checkpoint import CheckpointManager
from src.storage.excel_exporter import ExcelBenchmarkExporter
from src.storage.latex_exporter import LatexExporter
from src.storage.thesis_chapter_generator import ThesisChapterGenerator
from src.visualization.plots import BenchmarkVisualizer
from src.benchmark.experiments_h2_h3 import (
    run_h2_baselines_study,
    run_h3_ablation_study,
    run_full_thesis_suite,
    aggregate_h2_results,
    export_h2_latex_and_plot,
    aggregate_h3_ablation_results,
    export_h3_latex_and_plot,
    build_overleaf_zip_file,
)

app = typer.Typer(
    help="AiAgents Task Solving Benchmark - Platforma Badawcza do Pracy Magisterskiej",
    add_completion=False,
)
console = Console()


@app.command()
def run(
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Dostawca LLM: ollama, groq, openai, openrouter"),
    tasks: Optional[str] = typer.Option(None, "--tasks", "-t", help="Lista ID zadań rozdzielona przecinkami"),
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Filtruj zadania wg kategorii"),
    difficulty: Optional[str] = typer.Option(None, "--difficulty", "-d", help="Filtruj zadania wg trudności (easy, medium, hard)"),
    baseline: str = typer.Option("solo", "--baseline", "-b", help="Baseline jednoagentowy: solo, reflexion, best_of_n"),
    ablation: str = typer.Option("full_swarm", "--ablation", "-a", help="Wariant ablacyjny roju: full_swarm, no_devil, no_fact_checker, no_coder_qa, minimal_triad"),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="Wznawiaj od ostatniego checkpointu"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Szybki test potoku w odizolowanym pliku checkpoint_dry_run.jsonl"),
):
    """
    Uruchamia benchmark porównawczy (Solo / Reflexion / Best-of-3 vs Multi-Agent Swarm / Ablacja).
    """
    task_list = [t.strip() for t in tasks.split(",")] if tasks else None
    runner = BenchmarkRunner(
        provider=provider,
        task_filter=task_list,
        category_filter=category,
        difficulty_filter=difficulty,
        resume=resume,
        dry_run=dry_run,
        baseline_mode=baseline,
        ablation_variant=ablation,
    )
    runner.run()


@app.command()
def gui(
    port: int = typer.Option(8000, "--port", "-p", help="Port serwera FastAPI / Vue 3 Dashboard"),
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="Host serwera"),
):
    """
    Uruchamia nowoczesny interfejs Vue 3 + Vuetify 3 Dashboard z API FastAPI.
    """
    import uvicorn
    console.print(f"[bold cyan]Uruchamiam Vue 3 + Vuetify 3 Dashboard (Praca Magisterska):[/bold cyan] [bold green]http://{host}:{port}[/bold green]")
    uvicorn.run("src.server:app", host=host, port=port, reload=False)


@app.command()
def ui():
    """
    Uruchamia pomocniczy interfejs Web (Streamlit Dashboard).
    """
    app_path = BASE_DIR / "src" / "ui" / "app.py"
    console.print(f"[bold green]Uruchamiam dashboard Streamlit:[/bold green] [underline]http://localhost:8501[/underline]")
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(app_path)])


@app.command()
def report():
    """
    Generuje raporty Excel, tabele LaTeX oraz szkic Rozdziału 5 na podstawie checkpointu.
    """
    chk_path = BASE_DIR / config.system.checkpoint_file
    if not chk_path.exists():
        console.print(f"[bold red]Błąd:[/bold red] Plik checkpointu {chk_path} nie istnieje!")
        raise typer.Exit(code=1)

    chk_mgr = CheckpointManager(chk_path)
    records = list(chk_mgr.load_completed_tasks().values())
    if not records:
        console.print("[yellow]Brak zapisanych rekordów w pliku checkpointu.[/yellow]")
        return

    df = pd.DataFrame(records)
    stats = compute_benchmark_statistics(df)

    excel_path = BASE_DIR / config.system.excel_output
    reports_dir = BASE_DIR / "results" / "reports"

    ExcelBenchmarkExporter.export(excel_path, df, stats)
    LatexExporter.export(reports_dir, df, stats)
    ThesisChapterGenerator.generate(reports_dir, df, stats)
    h2_s = aggregate_h2_results(dry_run=False)
    if h2_s.get("available"):
        export_h2_latex_and_plot(h2_s)
    h3_s = aggregate_h3_ablation_results(dry_run=False)
    if h3_s.get("available"):
        export_h3_latex_and_plot(h3_s)
    zip_path = build_overleaf_zip_file()
    console.print(f"[bold green][OK] Zaktualizowano arkusz Excel:[/bold green] {excel_path}")
    console.print(f"[bold green][OK] Zaktualizowano tabele LaTeX i Rozdział 5 w:[/bold green] {reports_dir}")
    console.print(f"[bold cyan][OK] Odświeżono paczkę Overleaf ZIP:[/bold cyan] {zip_path}")


@app.command()
def plot(show: bool = typer.Option(False, "--show", help="Wyświetl okna wykresów po wygenerowaniu")):
    chk_path = BASE_DIR / config.system.checkpoint_file
    if not chk_path.exists():
        console.print(f"[bold red]Błąd:[/bold red] Plik checkpointu {chk_path} nie istnieje!")
        raise typer.Exit(code=1)

    chk_mgr = CheckpointManager(chk_path)
    records = list(chk_mgr.load_completed_tasks().values())
    if not records:
        console.print("[yellow]Brak rekordów do narysowania wykresów.[/yellow]")
        return

    df = pd.DataFrame(records)
    h2_df, h3_df = load_h2_h3_dataframes()
    figures_dir = BASE_DIR / "results" / "figures"
    BenchmarkVisualizer.generate_all_plots(df, figures_dir, show=show, h2_df=h2_df, h3_df=h3_df)
    console.print(f"[bold green][OK] Wygenerowano komplet wykresów 300 DPI w:[/bold green] {figures_dir}")


def load_h2_h3_dataframes() -> tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    excel_path = BASE_DIR / config.system.excel_output
    if not excel_path.exists():
        return None, None

    excel_file = pd.ExcelFile(excel_path)
    h2_df = pd.read_excel(excel_file, sheet_name="Hipoteza_H2_Baselines") if "Hipoteza_H2_Baselines" in excel_file.sheet_names else None
    h3_df = pd.read_excel(excel_file, sheet_name="Hipoteza_H3_Ablacja") if "Hipoteza_H3_Ablacja" in excel_file.sheet_names else None
    return h2_df, h3_df


@app.command("draft-chapter")
def draft_chapter():
    """
    Generuje gotowy szkic Rozdziału 5 Pracy Magisterskiej (Markdown + LaTeX) na podstawie wyników.
    """
    chk_path = BASE_DIR / config.system.checkpoint_file
    if not chk_path.exists():
        console.print(f"[bold red]Błąd:[/bold red] Plik checkpointu {chk_path} nie istnieje!")
        raise typer.Exit(code=1)

    chk_mgr = CheckpointManager(chk_path)
    records = list(chk_mgr.load_completed_tasks().values())
    if not records:
        console.print("[yellow]Brak rekordów do wygenerowania rozdziału.[/yellow]")
        return

    df = pd.DataFrame(records)
    stats = compute_benchmark_statistics(df)
    reports_dir = BASE_DIR / "results" / "reports"

    md_path, tex_path = ThesisChapterGenerator.generate(reports_dir, df, stats)
    console.print(f"[bold green][OK] Wygenerowano szkic rozdziału Markdown:[/bold green] {md_path}")
    console.print(f"[bold green][OK] Wygenerowano szkic rozdziału LaTeX:[/bold green] {tex_path}")


@app.command()
def audit():
    """
    Przeprowadza audyt rygoru statystycznego, higieny danych, hipotez H1-H4 oraz symulację kaskadową.
    """
    chk_path = BASE_DIR / config.system.checkpoint_file
    if not chk_path.exists():
        console.print(f"[bold red]Błąd:[/bold red] Plik checkpointu {chk_path} nie istnieje!")
        raise typer.Exit(code=1)

    records = list(CheckpointManager(chk_path).load_completed_tasks().values())
    if not records:
        console.print("[yellow]Brak rekordów w checkpoint.jsonl.[/yellow]")
        return

    df = pd.DataFrame(records)
    stats = compute_benchmark_statistics(df)
    audit_res = audit_dataset_and_calibration(df, stats)
    cascades = simulate_cascade_routing(df)

    t_hyp = Table(title="Weryfikacja Hipotez Magisterskich (H1 - H4)", box=box.ROUNDED, header_style="bold cyan")
    t_hyp.add_column("ID", no_wrap=True)
    t_hyp.add_column("Hipoteza Badawcza", ratio=2)
    t_hyp.add_column("Status", no_wrap=True)
    t_hyp.add_column("Metryki Empiryczne", ratio=2)
    for h in audit_res.get("hypotheses", []):
        st = h["status"]
        badge = "[bold green]POTWIERDZONA[/bold green]" if st == "confirmed" else ("[yellow]CZĘŚCIOWA[/yellow]" if st == "partial" else "[red]ODRZUCONA[/red]")
        t_hyp.add_row(h["id"], h["title"], badge, h["metric_summary"])
    console.print(t_hyp)

    t_casc = Table(title="Symulacja Hybrydowych Architektur Kaskadowych", box=box.ROUNDED, header_style="bold magenta")
    t_casc.add_column("Polityka Routingu", width=38)
    t_casc.add_column("Śr. Wynik", justify="right")
    t_casc.add_column("Śr. Tokeny", justify="right")
    t_casc.add_column("Oszczędność Tok.", justify="right")
    t_casc.add_column("Przyspieszenie", justify="right")
    for c in cascades:
        t_casc.add_row(
            c["name"],
            f"{c['mean_score']:.2f} pkt",
            f"{c['mean_tokens']:.0f}",
            f"{c['token_savings_pct']:+.1f}%",
            f"{c['speedup_vs_swarm']:.2f}x",
        )
    console.print(t_casc)

    hyg = audit_res.get("hygiene", {})
    if not hyg.get("is_clean", True):
        console.print(
            f"[bold yellow][UWAGA - HIGIENA DANYCH]:[/bold yellow] Wykryto rekordy testowe Dry-Run Mock w pliku produkcyjnym: "
            f"{hyg.get('mock_task_ids', [])}"
        )


@app.command("run-h2")
def run_h2(
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Dostawca LLM"),
    subset_10: bool = typer.Option(False, "--subset-10/--full", help="Uruchom na 10 zadaniach diagnostycznych lub pełnych 35"),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="Wznawiaj od checkpoint_h2_baselines.jsonl"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Test potoku na sucho"),
):
    """
    Szybki eksperyment Hipotezy H2: dogrywa wyłącznie Solo Reflexion i Solo Best-of-3 bez ponownego liczenia Roju.
    """
    console.print("[bold cyan]Uruchamiam szybki potok Hipotezy H2 (Reflexion + Best-of-3)...[/bold cyan]")
    summary = run_h2_baselines_study(provider=provider, use_subset_10=subset_10, resume=resume, dry_run=dry_run)
    console.print(f"[bold green][OK] Zakończono H2 dla N={summary.get('n_paired_tasks', 0)} zadań![/bold green]")


@app.command("run-h3")
def run_h3(
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Dostawca LLM"),
    variants: Optional[str] = typer.Option(None, "--variants", "-v", help="Warianty po przecinku (domyślnie: no_devil,no_fact_checker,no_coder_qa,minimal_triad)"),
    subset_10: bool = typer.Option(True, "--subset-10/--full", help="Domyślnie 10 reprezentatywnych zadań diagnostycznych (--full dla wszystkich 35)"),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="Wznawiaj od checkpointów ablacji"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Test potoku ablacji na sucho"),
):
    """
    Eksperyment Hipotezy H3: uruchamia warianty ablacyjne roju i generuje tabela_ablacji_h3.tex + wykres 300 DPI.
    """
    v_list = [v.strip() for v in variants.split(",") if v.strip()] if variants else None
    console.print("[bold cyan]Uruchamiam potok Badania Ablacyjnego Hipotezy H3...[/bold cyan]")
    summary = run_h3_ablation_study(variants=v_list, provider=provider, use_subset_10=subset_10, resume=resume, dry_run=dry_run)
    console.print(f"[bold green][OK] Zakończono H3! Przeanalizowano {len(summary.get('variants', []))} wariantów.[/bold green]")


@app.command("run-all")
def run_all(
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Dostawca LLM: ollama, groq, openai, openrouter"),
    fresh: bool = typer.Option(False, "--fresh", help="Wyczyść stare checkpointy (z automatycznym backupem) i policz wszystko od zera"),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="Wznawiaj od istniejących checkpointów (użyj --no-resume lub --fresh dla czystego startu)"),
    h2_subset_10: bool = typer.Option(False, "--h2-subset-10/--h2-full", help="Dla H2: domyślnie pełne 35 zadań (--h2-subset-10 dla szybkich 10 zadań)"),
    h3_subset_10: bool = typer.Option(True, "--h3-subset-10/--h3-full", help="Dla H3: domyślnie 10 zadań diagnostycznych (--h3-full dla pełnych 35 zadań)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Szybki test wszystkich 4 etapów bez odpytywania LLM"),
):
    """
    Kompletny pakiet magisterski (1 komenda na noc): H1+H4 (35 zadań) -> H2 (Reflexion + Best-of-3) -> H3 (Ablacja) -> Raporty LaTeX, Wykresy 300 DPI i Paczka Overleaf ZIP.
    """
    effective_resume = False if fresh else resume
    console.print(
        "[bold magenta]=== URUCHAMIAM KOMPLETNY PAKIET MAGISTERSKI (H1 + H2 + H3 + H4 + OVERLEAF ZIP) ===[/bold magenta]"
    )
    console.print(
        f"[dim]Dostawca:[/dim] {provider or config.system.default_provider} | "
        f"[dim]Wznawianie:[/dim] {effective_resume} | "
        f"[dim]H2:[/dim] {'10 zadań' if h2_subset_10 else '35 zadań'} | "
        f"[dim]H3 Ablacja:[/dim] {'10 zadań' if h3_subset_10 else '35 zadań'}"
    )
    try:
        res = run_full_thesis_suite(
            provider=provider,
            resume=effective_resume,
            dry_run=dry_run,
            h2_subset_10=h2_subset_10,
            h3_subset_10=h3_subset_10,
        )
    except RuntimeError as err:
        console.print(f"[bold red][BŁĄD ŚRODOWISKA]:[/bold red] {err}")
        raise typer.Exit(code=1)

    mins = round(res.get("elapsed_seconds", 0) / 60.0, 1)
    console.print(f"\n[bold green]=== PAKIET MAGISTERSKI ZAKOŃCZONY POMYŚLNIE ({mins} min) ===[/bold green]")
    if res.get("overleaf_zip"):
        console.print(f"[bold cyan][GOTOWA PACZKA OVERLEAF]:[/bold cyan] [underline]{res['overleaf_zip']}[/underline]")
    if not dry_run:
        audit()


if __name__ == "__main__":
    app()
