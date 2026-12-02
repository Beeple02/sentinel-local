"""Benchmark comparatif des différents détecteurs et configurations."""

import time
import argparse
import cv2
import numpy as np
from pathlib import Path
import sys

# Ajouter le chemin du projet
sys.path.insert(0, str(Path(__file__).parent.parent))

from sentinel.cli import _detector, _frame_source
from sentinel.config import load


def benchmark_detector(config_path, frames_to_test=100):
    """Benchmark un détecteur spécifique."""
    print(f"\n{'='*60}")
    print(f"Benchmark: {config_path}")
    print(f"{'='*60}")
    
    # Charger la configuration
    try:
        cfg = load(config_path)
    except Exception as e:
        print(f"[ERROR] Erreur chargement config: {e}")
        return None
    
    # Créer la source vidéo
    source = _frame_source(cfg, "synthetic")
    
    # Créer le détecteur
    detector = _detector(cfg)
    
    # Variables de benchmark
    total_frames = 0
    total_time = 0
    total_inference_time = 0
    frame_times = []
    
    print(f"Détecteur: {cfg['detector']}")
    print(f"Résolution: {cfg['width']}x{cfg['height']}")
    print(f"FPS cible: {cfg['fps']}")
    print(f"Taille entrée modèle: {cfg.get('yolo_input_size', 'N/A')}")
    print(f"\nDémarrage du benchmark sur {frames_to_test} frames...")
    
    try:
        while total_frames < frames_to_test:
            # Lire une frame
            frame_start = time.perf_counter()
            frame, _ = source.read()
            if frame is None:
                continue
            
            # Détection
            inference_start = time.perf_counter()
            detections = detector.detect(frame)
            inference_time = time.perf_counter() - inference_start
            
            # Calcul du temps total pour cette frame
            frame_time = time.perf_counter() - frame_start
            
            # Accumuler
            total_frames += 1
            total_time += frame_time
            total_inference_time += inference_time
            frame_times.append(frame_time)
            
            # Afficher la progression
            if total_frames % 20 == 0:
                avg_fps = total_frames / max(0.001, total_time)
                avg_inference_ms = (total_inference_time / total_frames) * 1000
                print(f"  Frame {total_frames}/{frames_to_test} - FPS: {avg_fps:.1f} - Inf: {avg_inference_ms:.1f}ms")
            
    except KeyboardInterrupt:
        print("\nBenchmark interrompu par l'utilisateur")
    finally:
        source.close()
    
    # Calcul des statistiques finales
    if total_frames > 0:
        avg_fps = total_frames / max(0.001, total_time)
        avg_frame_time = total_time / total_frames * 1000  # en ms
        avg_inference_ms = (total_inference_time / total_frames) * 1000
        
        # Calcul du FPS max (meilleure frame)
        min_frame_time = min(frame_times) if frame_times else 0
        max_fps = 1 / max(0.001, min_frame_time)
        
        # Calcul du FPS min (pire frame)
        max_frame_time = max(frame_times) if frame_times else 0
        min_fps = 1 / max(0.001, max_frame_time)
        
        # Calcul du percentile 95
        frame_times_sorted = sorted(frame_times)
        percentile_95 = frame_times_sorted[int(len(frame_times_sorted) * 0.95)] if frame_times_sorted else 0
        fps_95 = 1 / max(0.001, percentile_95)
        
        print(f"\n{'='*60}")
        print("RÉSULTATS DU BENCHMARK:")
        print(f"{'='*60}")
        print(f"Frames analysées: {total_frames}")
        print(f"Temps total: {total_time:.2f}s")
        print(f"FPS moyen: {avg_fps:.2f}")
        print(f"FPS max (meilleure frame): {max_fps:.2f}")
        print(f"FPS min (pire frame): {min_fps:.2f}")
        print(f"FPS au 95e percentile: {fps_95:.2f}")
        print(f"Temps de frame moyen: {avg_frame_time:.1f}ms")
        print(f"Temps d'inférence moyen: {avg_inference_ms:.1f}ms")
        print(f"% temps inférence: {(avg_inference_ms / avg_frame_time * 100):.1f}%")
        
        return {
            "config": config_path,
            "detector": cfg["detector"],
            "resolution": f"{cfg['width']}x{cfg['height']}",
            "input_size": cfg.get("yolo_input_size", "N/A"),
            "total_frames": total_frames,
            "avg_fps": avg_fps,
            "max_fps": max_fps,
            "min_fps": min_fps,
            "fps_95": fps_95,
            "avg_inference_ms": avg_inference_ms,
            "avg_frame_time": avg_frame_time,
            "inference_percentage": (avg_inference_ms / avg_frame_time * 100)
        }
    
    return None


def benchmark_all():
    """Benchmark toutes les configurations disponibles."""
    configs = [
        "configs/person.toml",          # OpenVINO 320px
        "configs/fast_person.toml",     # YOLOv8 light 320px
    ]
    
    # Vérifier l'existence des fichiers
    existing_configs = []
    for config in configs:
        if Path(config).exists():
            existing_configs.append(config)
        else:
            print(f"[WARN]  Configuration non trouvée: {config}")
    
    if not existing_configs:
        print("Aucune configuration trouvée!")
        return
    
    results = []
    
    for config in existing_configs:
        result = benchmark_detector(config, frames_to_test=200)
        if result:
            results.append(result)
    
    # Afficher le tableau comparatif
    print(f"\n{'='*80}")
    print("TABLEAU COMPARATIF DES PERFORMANCES")
    print(f"{'='*80}")
    print(f"{'Configuration':<25} {'Détecteur':<12} {'FPS moyen':<10} {'FPS 95%':<10} {'Inf (ms)':<10} {'% Inf':<8}")
    print(f"{'-'*80}")
    
    for result in results:
        print(f"{result['config']:<25} {result['detector']:<12} {result['avg_fps']:<10.1f} {result['fps_95']:<10.1f} {result['avg_inference_ms']:<10.1f} {result['inference_percentage']:<8.1f}")
    
    # Déterminer le gagnant
    if results:
        best = max(results, key=lambda x: x['avg_fps'])
        print(f"\n[WINNER] MEILLEURE CONFIGURATION: {best['config']}")
        print(f"   Détecteur: {best['detector']}")
        print(f"   FPS moyen: {best['avg_fps']:.1f}")
        print(f"   Temps d'inférence: {best['avg_inference_ms']:.1f}ms")
    
    return results


def benchmark_webcam():
    """Benchmark avec une vraie webcam."""
    print(f"\n{'='*60}")
    print("BENCHMARK WEBCAM RÉELLE")
    print(f"{'='*60}")
    
    # Ouvrir la webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Impossible d'ouvrir la webcam!")
        return
    
    # Configurer la résolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    # Lire quelques frames pour initialiser
    for _ in range(10):
        cap.read()
    
    # Benchmark de l'acquisition seule
    print("Benchmark de l'acquisition webcam...")
    frames = 100
    start = time.perf_counter()
    
    for i in range(frames):
        ret, _ = cap.read()
        if not ret:
            print(f"[ERROR] Erreur d'acquisition à la frame {i}")
            break
        
        if (i + 1) % 20 == 0:
            elapsed = time.perf_counter() - start
            fps = (i + 1) / elapsed
            print(f"  Frame {i+1}/{frames} - FPS: {fps:.1f}")
    
    elapsed = time.perf_counter() - start
    fps = frames / elapsed
    
    cap.release()
    
    print(f"\nRésultats acquisition webcam:")
    print(f"  Frames: {frames}")
    print(f"  Temps: {elapsed:.2f}s")
    print(f"  FPS: {fps:.2f}")
    print(f"  Temps par frame: {(elapsed/frames*1000):.1f}ms")
    
    return fps


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Benchmark des performances Sentinel")
    parser.add_argument("--config", help="Config spécifique à benchmark")
    parser.add_argument("--frames", type=int, default=200, help="Nombre de frames à tester")
    parser.add_argument("--all", action="store_true", help="Benchmark toutes les configs")
    parser.add_argument("--webcam", action="store_true", help="Benchmark webcam seule")
    
    args = parser.parse_args()
    
    if args.webcam:
        benchmark_webcam()
    elif args.config:
        benchmark_detector(args.config, args.frames)
    elif args.all:
        benchmark_all()
    else:
        print("Utilisation: python benchmark_fps.py [--config FILE] [--frames N] [--all] [--webcam]")
        print("Exemples:")
        print("  python benchmark_fps.py --all")
        print("  python benchmark_fps.py --config configs/fast_person.toml --frames 300")
        print("  python benchmark_fps.py --webcam")