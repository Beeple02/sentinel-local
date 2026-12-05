#!/usr/bin/env python3
"""
Benchmarks module pour Sentinel - Point d'entree principal.

Usage:
    python -m benchmarks [fast|slow] [options]
    python -m benchmarks --help
"""

import argparse
import csv
import json
import sys
from pathlib import Path


def main():
    from sentinel.console import configure_stdio

    configure_stdio()
    parser = argparse.ArgumentParser(description="Benchmarks Sentinel")
    subparsers = parser.add_subparsers(dest="command", help="Commande a executer")

    # Parser pour fast benchmark
    fast_parser = subparsers.add_parser("fast", help="Benchmark rapide (2-3 minutes)")
    fast_parser.add_argument("--video", required=True, help="Chemin vers video MP4")
    fast_parser.add_argument("--duration", type=int, default=60, help="Duree benchmark en secondes")
    fast_parser.add_argument(
        "--models", nargs="+", default=["motion", "yolo", "hybrid"], help="Modeles a evaluer"
    )
    fast_parser.add_argument(
        "--output-dir", default="./benchmark_results", help="Dossier de sortie"
    )
    fast_parser.add_argument("--target-fps", type=int, default=15, help="FPS cible pour streaming")
    fast_parser.add_argument(
        "--gt", default=None, help="Chemin explicite vers un ground truth Ostrich v2"
    )
    fast_parser.add_argument(
        "--iou-threshold", type=float, default=0.5, help="Seuil IoU pour un true positive"
    )

    # Parser pour slow benchmark
    slow_parser = subparsers.add_parser("slow", help="Benchmark complet (15-30 minutes)")
    slow_parser.add_argument(
        "--videos-dir", default="./videos", help="Dossier contenant les videos de test"
    )
    slow_parser.add_argument(
        "--duration", type=int, default=300, help="Duree max par scenario (secondes)"
    )
    slow_parser.add_argument(
        "--models", nargs="+", default=["motion", "yolo", "hybrid"], help="Modeles a evaluer"
    )
    slow_parser.add_argument(
        "--scenario",
        choices=["all", "simple", "complex"],
        default="all",
        help="Deprecated compatibility flag; all discovered videos run",
    )
    slow_parser.add_argument(
        "--output-dir", default="./benchmark_results_comprehensive", help="Dossier de sortie"
    )

    # Parser pour analyse resultats
    analyze_parser = subparsers.add_parser("analyze", help="Analyser resultats existants")
    analyze_parser.add_argument(
        "--results-dir", required=True, help="Dossier contenant les resultats"
    )
    analyze_parser.add_argument(
        "--format",
        choices=["summary", "detailed", "report"],
        default="summary",
        help="Format d'analyse",
    )

    args = parser.parse_args()

    if args.command == "fast":
        from benchmarks.fast_benchmark import main as fast_main

        fast_args = [
            "--video",
            args.video,
            "--duration",
            str(args.duration),
            "--models",
            ",".join(args.models),
            "--output-dir",
            args.output_dir,
            "--target-fps",
            str(args.target_fps),
            "--iou-threshold",
            str(args.iou_threshold),
        ]
        if args.gt:
            fast_args += ["--gt", args.gt]
        fast_main(fast_args)

    elif args.command == "slow":
        from benchmarks.slow_benchmark import main as slow_main

        slow_main(
            [
                "--videos-dir",
                args.videos_dir,
                "--duration",
                str(args.duration),
                "--models",
                *args.models,
                "--scenario",
                args.scenario,
                "--output-dir",
                args.output_dir,
            ]
        )

    elif args.command == "analyze":
        analyze_results(args.results_dir, args.format)

    else:
        # Mode interactif
        print("[START] BENCHMARKS SENTINEL")
        print("=" * 50)
        print("\nChoix disponibles:")
        print("1. Fast Benchmark (2-3 minutes)")
        print("2. Slow Benchmark (15-30 minutes)")
        print("3. Analyser resultats existants")
        print("\nUsage:")
        print("  python -m benchmarks fast --video ./path/to/video.mp4")
        print("  python -m benchmarks slow --videos-dir ./videos")
        print("  python -m benchmarks analyze --results-dir ./benchmark_results")
        sys.exit(1)


def analyze_results(results_dir: str, format: str = "summary"):
    """Analyse les resultats de benchmark."""
    results_path = Path(results_dir)
    if not results_path.exists():
        print(f"[ERROR] Dossier non trouve: {results_dir}")
        return

    # Chercher fichiers resultats
    json_files = list(results_path.glob("*.json"))
    csv_files = list(results_path.glob("*.csv"))

    if not json_files and not csv_files:
        print(f"[ERROR] Aucun fichier resultat trouve dans {results_dir}")
        return

    print(f"[METRICS] ANALYSE RESULTATS ({format.upper()})")
    print("=" * 60)

    if format == "summary":
        # Resume simple
        for csv_file in csv_files[:3]:  # Premiers 3 CSV
            print(f"\n[CHART] {csv_file.name}:")
            try:
                with open(csv_file, "r", encoding="utf-8") as f:
                    reader = csv.reader(f)
                    header = next(reader)
                    print(f"   Champs: {', '.join(header)}")

                    # Lire premieres lignes
                    for i, row in enumerate(reader):
                        if i >= 3:
                            break
                        print(f"   Ligne {i + 1}: {row}")
            except (OSError, ValueError, csv.Error, StopIteration) as e:
                print(f"   [ERROR] Erreur lecture: {e}")

    elif format == "detailed":
        # Analyse detaillee
        for json_file in json_files[:2]:
            print(f"\n[LIST] {json_file.name}:")
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)

                    if "results" in data:
                        print(f"   Scenarios: {len(data['results'])}")
                        for scenario, models in data["results"].items():
                            print(f"   - {scenario}: {len(models)} modeles")
            except (OSError, ValueError, csv.Error) as e:
                print(f"   [ERROR] Erreur lecture: {e}")

    elif format == "report":
        # Generer rapport
        print("\n[TARGET] RAPPORT SYNTHETIQUE")

        # Collecter toutes les donnees
        all_data = []
        for csv_file in csv_files:
            try:
                with open(csv_file, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        all_data.append(row)  # noqa: PERF402 - row is a CSV dict, not a list to copy
            except (OSError, csv.Error):
                pass

        if all_data:
            # Analyser par modele
            models = {row.get("model", "") for row in all_data}
            print(f"   Modeles evalues: {', '.join(models)}")

            # Calculer moyennes
            for model in models:
                model_data = [d for d in all_data if d.get("model") == model]
                if model_data:
                    avg_fps = sum(float(d.get("avg_fps", 0)) for d in model_data) / len(model_data)
                    avg_f1 = sum(float(d.get("f1_score", 0)) for d in model_data) / len(model_data)
                    print(f"   - {model}: FPS moyen {avg_fps:.1f}, F1 moyen {avg_f1:.3f}")


if __name__ == "__main__":
    main()
