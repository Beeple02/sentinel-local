#!/usr/bin/env python3
"""
Benchmarks module pour Sentinel - Point d'entree principal.

Usage:
    python -m benchmarks [fast|slow] [options]
    python -m benchmarks --help
"""

import argparse
import sys
from pathlib import Path

from benchmarks.fast_benchmark import FastBenchmark, BenchmarkConfig
from benchmarks.slow_benchmark import ComprehensiveBenchmark, create_default_scenarios


def main():
    parser = argparse.ArgumentParser(description="Benchmarks Sentinel")
    subparsers = parser.add_subparsers(dest="command", help="Commande a executer")
    
    # Parser pour fast benchmark
    fast_parser = subparsers.add_parser("fast", help="Benchmark rapide (2-3 minutes)")
    fast_parser.add_argument("--video", required=True, help="Chemin vers video MP4")
    fast_parser.add_argument("--duration", type=int, default=60, help="Duree benchmark en secondes")
    fast_parser.add_argument("--models", nargs="+", default=["motion", "yolo", "hybrid"], 
                           help="Modeles a evaluer")
    fast_parser.add_argument("--output-dir", default="./benchmark_results", 
                           help="Dossier de sortie")
    
    # Parser pour slow benchmark
    slow_parser = subparsers.add_parser("slow", help="Benchmark complet (15-30 minutes)")
    slow_parser.add_argument("--videos-dir", default="./videos", 
                           help="Dossier contenant les videos de test")
    slow_parser.add_argument("--duration", type=int, default=300, 
                           help="Duree max par scenario (secondes)")
    slow_parser.add_argument("--models", nargs="+", default=["motion", "yolo", "hybrid"], 
                           help="Modeles a evaluer")
    slow_parser.add_argument("--scenario", choices=["all", "simple", "complex"], default="all",
                           help="Type de scenario")
    slow_parser.add_argument("--output-dir", default="./benchmark_results_comprehensive", 
                           help="Dossier de sortie")
    
    # Parser pour analyse resultats
    analyze_parser = subparsers.add_parser("analyze", help="Analyser resultats existants")
    analyze_parser.add_argument("--results-dir", required=True, help="Dossier contenant les resultats")
    analyze_parser.add_argument("--format", choices=["summary", "detailed", "report"], default="summary",
                              help="Format d'analyse")
    
    args = parser.parse_args()
    
    if args.command == "fast":
        from benchmarks.fast_benchmark import main as fast_main
        fast_main()
    
    elif args.command == "slow":
        from benchmarks.slow_benchmark import main as slow_main
        slow_main()
    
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
    import json
    import csv
    from pathlib import Path
    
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
                with open(csv_file, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    header = next(reader)
                    print(f"   Champs: {', '.join(header)}")
                    
                    # Lire premieres lignes
                    for i, row in enumerate(reader):
                        if i >= 3:
                            break
                        print(f"   Ligne {i+1}: {row}")
            except Exception as e:
                print(f"   [ERROR] Erreur lecture: {e}")
    
    elif format == "detailed":
        # Analyse detaillee
        for json_file in json_files[:2]:
            print(f"\n📋 {json_file.name}:")
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    if "results" in data:
                        print(f"   Scenarios: {len(data['results'])}")
                        for scenario, models in data["results"].items():
                            print(f"   - {scenario}: {len(models)} modeles")
            except Exception as e:
                print(f"   [ERROR] Erreur lecture: {e}")
    
    elif format == "report":
        # Generer rapport
        print("\n[TARGET] RAPPORT SYNTHETIQUE")
        
        # Collecter toutes les donnees
        all_data = []
        for csv_file in csv_files:
            try:
                with open(csv_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        all_data.append(row)
            except:
                pass
        
        if all_data:
            # Analyser par modele
            models = set(row.get("model", "") for row in all_data)
            print(f"   Modeles evalues: {', '.join(models)}")
            
            # Calculer moyennes
            for model in models:
                model_data = [d for d in all_data if d.get("model") == model]
                if model_data:
                    avg_fps = sum(float(d.get("avg_fps", 0)) for d in model_data) / len(model_data)
                    avg_f1 = sum(float(d.get("f1_score", 0)) for d in model_data) / len(model_data)
                    print(f"   • {model}: FPS moyen {avg_fps:.1f}, F1 moyen {avg_f1:.3f}")


if __name__ == "__main__":
    main()