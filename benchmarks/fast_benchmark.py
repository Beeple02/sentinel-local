#!/usr/bin/env python3
"""
FAST BENCHMARK pour Sentinel - Benchmark court (2-3 minutes)
Évalue les 3 modèles rapidement avec métriques clés.

Usage:
    python -m benchmarks.fast_benchmark --duration 60 --video ./path/to/video.mp4
"""

import argparse
import csv
import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

# Ajouter le chemin du projet
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import cv2
    from sentinel.core.world import Detection, World
    from sentinel.io.detectors import (
        HybridDetector,
        MotionDetector,
        YOLOv8LightDetector
    )
except ImportError as e:
    print(f"❌ Erreur import: {e}")
    print("Installe d'abord sentinel avec: pip install -e .")
    sys.exit(1)


@dataclass
class BenchmarkMetrics:
    """Métriques de benchmark."""
    model_name: str
    total_frames: int
    processed_frames: int
    total_time: float
    avg_fps: float
    avg_latency_ms: float
    avg_cpu_percent: float
    avg_memory_mb: float
    detections_per_frame: float
    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    
    # Métriques avancées
    detection_stability: float = 0.0  # Variation du nombre de détections
    jitter_ms: float = 0.0  # Variation de latence
    detection_confidence_avg: float = 0.0


@dataclass 
class BenchmarkConfig:
    """Configuration du benchmark."""
    video_path: str
    duration_seconds: int
    warmup_frames: int = 30
    target_fps: int = 15
    models: List[str] = None  # "motion", "yolo", "hybrid"
    output_dir: str = "./benchmark_results"
    
    def __post_init__(self):
        if self.models is None:
            self.models = ["motion", "yolo", "hybrid"]
        
        # Créer le dossier de sortie
        os.makedirs(self.output_dir, exist_ok=True)


class FastBenchmark:
    """Benchmark rapide pour évaluer les modèles Sentinel."""
    
    def __init__(self, config: BenchmarkConfig):
        self.config = config
        self.video_cap = None
        self.ground_truth = self._load_ground_truth()
        
    def _load_ground_truth(self) -> Optional[Dict]:
        """Charge ground truth si disponible."""
        # Chercher fichier JSON correspondant
        video_stem = Path(self.config.video_path).stem
        gt_paths = [
            f"../datasets/ground_truth_v2/ostrich_v2_gt_{video_stem}.json",
            f"../datasets/ground_truth/ostrich_gt_{video_stem}.json",
            f"../datasets/ground_truth_full/ostrich_gt_{video_stem}.json"
        ]
        
        for gt_path in gt_paths:
            if os.path.exists(gt_path):
                print(f"✅ Ground truth trouvé: {gt_path}")
                with open(gt_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        
        print("⚠️  Aucun ground truth trouvé - métriques de précision limitées")
        return None
    
    def _create_detector(self, model_name: str):
        """Crée le détecteur approprié."""
        if model_name == "motion":
            return MotionDetector(min_area=300)
        
        elif model_name == "yolo":
            return YOLOv8LightDetector(
                model_path="yolov8n.pt",
                confidence=0.25,
                device="cpu"
            )
        
        elif model_name == "hybrid":
            return HybridDetector(
                min_area=300,
                yolo_confidence=0.4,
                yolo_check_interval=30,  # Modifié de 3 à 30 pour performance
                track_timeout=20
            )
        
        else:
            raise ValueError(f"Modèle inconnu: {model_name}")
    
    def _get_frame_ground_truth(self, frame_idx: int) -> List[Detection]:
        """Extrait ground truth pour une frame spécifique."""
        if not self.ground_truth:
            return []
        
        frame_key = f"frame_{frame_idx:06d}"
        gt_data = self.ground_truth.get("frames", {}).get(frame_key, [])
        
        detections = []
        for gt in gt_data:
            bbox = gt.get("bbox", [0, 0, 0, 0])
            conf = gt.get("confidence", 0.5)
            # Convertir [x, y, w, h] en Detection
            detections.append(Detection(
                x=bbox[0] + bbox[2] // 2,  # centre x
                y=bbox[1] + bbox[3] // 2,  # centre y
                width=bbox[2],
                height=bbox[3],
                confidence=conf,
                label="person"
            ))
        
        return detections
    
    def _calculate_metrics(
        self, 
        detected: List[Detection], 
        ground_truth: List[Detection],
        iou_threshold: float = 0.5
    ) -> Tuple[int, int, int]:
        """Calcule TP, FP, FN avec IoU matching."""
        if not ground_truth:
            return 0, len(detected), 0
        
        # Matrice IoU
        iou_matrix = np.zeros((len(ground_truth), len(detected)))
        for i, gt in enumerate(ground_truth):
            for j, det in enumerate(detected):
                # Calcul IoU simplifié
                gt_box = [gt.x - gt.width/2, gt.y - gt.height/2, gt.width, gt.height]
                det_box = [det.x - det.width/2, det.y - det.height/2, det.width, det.height]
                
                # Intersection
                x1 = max(gt_box[0], det_box[0])
                y1 = max(gt_box[1], det_box[1])
                x2 = min(gt_box[0] + gt_box[2], det_box[0] + det_box[2])
                y2 = min(gt_box[1] + gt_box[3], det_box[1] + det_box[3])
                
                if x2 > x1 and y2 > y1:
                    intersection = (x2 - x1) * (y2 - y1)
                    union = gt_box[2] * gt_box[3] + det_box[2] * det_box[3] - intersection
                    iou_matrix[i, j] = intersection / union
        
        # Matching greedy
        matched_gt = set()
        matched_det = set()
        
        for i in range(len(ground_truth)):
            for j in range(len(detected)):
                if iou_matrix[i, j] >= iou_threshold and i not in matched_gt and j not in matched_det:
                    matched_gt.add(i)
                    matched_det.add(j)
        
        tp = len(matched_det)
        fp = len(detected) - tp
        fn = len(ground_truth) - tp
        
        return tp, fp, fn
    
    def run_model_benchmark(self, model_name: str) -> BenchmarkMetrics:
        """Exécute le benchmark pour un modèle spécifique."""
        print(f"\n{'='*60}")
        print(f"🧪 BENCHMARK {model_name.upper()}")
        print(f"{'='*60}")
        
        # Initialiser
        detector = self._create_detector(model_name)
        self.video_cap = cv2.VideoCapture(self.config.video_path)
        
        if not self.video_cap.isOpened():
            print(f"❌ Erreur ouverture vidéo: {self.config.video_path}")
            return None
        
        fps = int(self.video_cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(fps * self.config.duration_seconds)
        
        print(f"📊 Configuration:")
        print(f"   Vidéo: {Path(self.config.video_path).name}")
        print(f"   Durée: {self.config.duration_seconds}s")
        print(f"   Frames: {total_frames}")
        print(f"   FPS source: {fps}")
        
        # Métriques
        frame_times = []
        detection_counts = []
        confidences = []
        tp_total, fp_total, fn_total = 0, 0, 0
        
        # Warmup
        print("🔥 Warmup...")
        for _ in range(self.config.warmup_frames):
            ret, frame = self.video_cap.read()
            if not ret:
                break
            detector.detect(frame)
        
        # Réinitialiser vidéo
        self.video_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        
        # Benchmark principal
        print("⚡ Benchmark en cours...")
        start_time = time.time()
        
        for frame_idx in range(total_frames):
            ret, frame = self.video_cap.read()
            if not ret:
                break
            
            # Détection
            frame_start = time.time()
            detections = detector.detect(frame)
            frame_time = (time.time() - frame_start) * 1000  # ms
            
            # Collecter métriques
            frame_times.append(frame_time)
            detection_counts.append(len(detections))
            
            # Confiance moyenne
            if detections:
                confidences.append(np.mean([d.confidence for d in detections]))
            
            # Comparaison ground truth
            gt_detections = self._get_frame_ground_truth(frame_idx)
            tp, fp, fn = self._calculate_metrics(detections, gt_detections)
            tp_total += tp
            fp_total += fp
            fn_total += fn
            
            # Affichage progression
            if frame_idx % 30 == 0:
                current_fps = (frame_idx + 1) / (time.time() - start_time)
                print(f"   Frame {frame_idx+1}/{total_frames} - FPS: {current_fps:.1f}")
        
        total_time = time.time() - start_time
        
        # Calcul métriques finales
        processed_frames = len(frame_times)
        
        # Prévenir division par zéro
        if processed_frames == 0:
            print(f"❌ Aucune frame traitée pour {model_name}")
            return None
        
        avg_fps = processed_frames / total_time
        avg_latency_ms = np.mean(frame_times)
        jitter_ms = np.std(frame_times)
        
        # Métriques de précision
        precision = tp_total / (tp_total + fp_total) if (tp_total + fp_total) > 0 else 0
        recall = tp_total / (tp_total + fn_total) if (tp_total + fn_total) > 0 else 0
        f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        # Stabilité des détections
        detection_stability = np.std(detection_counts) / np.mean(detection_counts) if np.mean(detection_counts) > 0 else 0
        
        metrics = BenchmarkMetrics(
            model_name=model_name,
            total_frames=total_frames,
            processed_frames=processed_frames,
            total_time=total_time,
            avg_fps=avg_fps,
            avg_latency_ms=avg_latency_ms,
            avg_cpu_percent=0.0,  # À implémenter avec psutil
            avg_memory_mb=0.0,    # À implémenter avec psutil
            detections_per_frame=np.mean(detection_counts),
            true_positives=tp_total,
            false_positives=fp_total,
            false_negatives=fn_total,
            precision=precision,
            recall=recall,
            f1_score=f1_score,
            detection_stability=detection_stability,
            jitter_ms=jitter_ms,
            detection_confidence_avg=np.mean(confidences) if confidences else 0.0
        )
        
        # Affichage résultats
        print(f"\n📊 RÉSULTATS {model_name.upper()}:")
        print(f"   FPS moyen: {avg_fps:.1f} ({self.config.target_fps} cible)")
        print(f"   Latence: {avg_latency_ms:.1f}ms (jitter: {jitter_ms:.1f}ms)")
        print(f"   Détections/frame: {metrics.detections_per_frame:.2f}")
        print(f"   Précision: {precision:.3f}, Rappel: {recall:.3f}, F1: {f1_score:.3f}")
        print(f"   Stabilité détection: {detection_stability:.3f}")
        
        return metrics
    
    def run_all_benchmarks(self) -> Dict[str, BenchmarkMetrics]:
        """Exécute tous les benchmarks."""
        all_metrics = {}
        
        for model in self.config.models:
            metrics = self.run_model_benchmark(model)
            if metrics:
                all_metrics[model] = metrics
            
            # Pause entre benchmarks
            if model != self.config.models[-1]:
                print("\n⏳ Pause 5 secondes...")
                time.sleep(5)
        
        return all_metrics
    
    def save_results(self, all_metrics: Dict[str, BenchmarkMetrics]):
        """Sauvegarde les résultats."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # CSV détaillé
        csv_path = os.path.join(self.config.output_dir, f"benchmark_fast_{timestamp}.csv")
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # En-tête
            writer.writerow([
                "model", "total_frames", "processed_frames", "total_time", 
                "avg_fps", "avg_latency_ms", "jitter_ms", "detections_per_frame",
                "true_positives", "false_positives", "false_negatives",
                "precision", "recall", "f1_score", "detection_stability",
                "detection_confidence_avg"
            ])
            
            # Données
            for model_name, metrics in all_metrics.items():
                writer.writerow([
                    model_name, metrics.total_frames, metrics.processed_frames,
                    metrics.total_time, metrics.avg_fps, metrics.avg_latency_ms,
                    metrics.jitter_ms, metrics.detections_per_frame,
                    metrics.true_positives, metrics.false_positives, metrics.false_negatives,
                    metrics.precision, metrics.recall, metrics.f1_score,
                    metrics.detection_stability, metrics.detection_confidence_avg
                ])
        
        # JSON complet
        json_path = os.path.join(self.config.output_dir, f"benchmark_fast_{timestamp}.json")
        results_dict = {
            "timestamp": timestamp,
            "config": asdict(self.config),
            "results": {k: asdict(v) for k, v in all_metrics.items()}
        }
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, default=str)
        
        # Rapport lisible
        report_path = os.path.join(self.config.output_dir, f"benchmark_fast_{timestamp}.md")
        self._generate_report(report_path, all_metrics, timestamp)
        
        print(f"\n💾 Résultats sauvegardés:")
        print(f"   CSV: {csv_path}")
        print(f"   JSON: {json_path}")
        print(f"   Rapport: {report_path}")
    
    def _generate_report(self, path: str, metrics: Dict[str, BenchmarkMetrics], timestamp: str):
        """Génère un rapport Markdown lisible."""
        with open(path, 'w', encoding='utf-8') as f:
            f.write(f"# 📊 RAPPORT BENCHMARK FAST - Sentinel\n\n")
            f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"**Vidéo:** {Path(self.config.video_path).name}\n")
            f.write(f"**Durée:** {self.config.duration_seconds}s\n\n")
            
            f.write("## 🏆 RÉSUMÉ DES PERFORMANCES\n\n")
            f.write("| Modèle | FPS ⚡ | Latence 📏 | Précision 🎯 | Rappel 🔍 | F1 📈 |\n")
            f.write("|--------|-------|------------|-------------|----------|------|\n")
            
            for model_name, m in metrics.items():
                f.write(f"| {model_name} | {m.avg_fps:.1f} | {m.avg_latency_ms:.1f}ms | {m.precision:.3f} | {m.recall:.3f} | {m.f1_score:.3f} |\n")
            
            f.write("\n## 📈 DÉTAILS PAR MODÈLE\n\n")
            
            for model_name, m in metrics.items():
                f.write(f"### {model_name.upper()}\n\n")
                f.write(f"- **FPS moyen:** {m.avg_fps:.1f} (cible: {self.config.target_fps})\n")
                f.write(f"- **Latence:** {m.avg_latency_ms:.1f}ms ± {m.jitter_ms:.1f}ms\n")
                f.write(f"- **Trames traitées:** {m.processed_frames}/{m.total_frames}\n")
                f.write(f"- **Détections/frame:** {m.detections_per_frame:.2f}\n")
                f.write(f"- **Stabilité:** {m.detection_stability:.3f}\n")
                f.write(f"- **Confiance moyenne:** {m.detection_confidence_avg:.3f}\n")
                f.write(f"- **Métriques précision:**\n")
                f.write(f"  - TP: {m.true_positives}, FP: {m.false_positives}, FN: {m.false_negatives}\n")
                f.write(f"  - Précision: {m.precision:.3f}, Rappel: {m.recall:.3f}, F1: {m.f1_score:.3f}\n\n")
            
            f.write("## 🎯 RECOMMANDATIONS\n\n")
            
            # Analyse comparative
            best_fps_model = max(metrics.items(), key=lambda x: x[1].avg_fps)[0]
            best_f1_model = max(metrics.items(), key=lambda x: x[1].f1_score)[0]
            
            f.write(f"- **Performance FPS:** {best_fps_model.upper()} est le plus rapide\n")
            f.write(f"- **Précision globale:** {best_f1_model.upper()} a le meilleur F1-score\n")
            
            f.write("\n## ⚙️ CONFIGURATION\n\n")
            f.write(f"```json\n{json.dumps(asdict(self.config), indent=2)}\n```\n")
    
    def cleanup(self):
        """Nettoyage."""
        if self.video_cap:
            self.video_cap.release()


def main():
    parser = argparse.ArgumentParser(description="Benchmark rapide Sentinel")
    parser.add_argument("--video", required=True, help="Chemin vers vidéo MP4")
    parser.add_argument("--duration", type=int, default=60, help="Durée benchmark en secondes")
    parser.add_argument("--models", nargs="+", default=["motion", "yolo", "hybrid"], 
                       help="Modèles à évaluer")
    parser.add_argument("--output-dir", default="./benchmark_results", 
                       help="Dossier de sortie")
    
    args = parser.parse_args()
    
    # Vérifier fichier vidéo
    if not os.path.exists(args.video):
        print(f"❌ Fichier vidéo non trouvé: {args.video}")
        sys.exit(1)
    
    # Configuration
    config = BenchmarkConfig(
        video_path=args.video,
        duration_seconds=args.duration,
        models=args.models,
        output_dir=args.output_dir
    )
    
    # Exécuter benchmark
    benchmark = FastBenchmark(config)
    
    try:
        print("🚀 LANCEMENT BENCHMARK FAST")
        print("="*60)
        
        all_metrics = benchmark.run_all_benchmarks()
        
        if all_metrics:
            benchmark.save_results(all_metrics)
            
            # Résumé final
            print("\n" + "🎯"*30)
            print("BENCHMARK FAST TERMINÉ!")
            print("🎯"*30)
            
            for model, metrics in all_metrics.items():
                status = "✅" if metrics.avg_fps >= config.target_fps else "⚠️"
                print(f"{status} {model:10} | FPS: {metrics.avg_fps:5.1f} | Latence: {metrics.avg_latency_ms:5.1f}ms | F1: {metrics.f1_score:.3f}")
        
        else:
            print("❌ Aucune métrique générée")
    
    except Exception as e:
        print(f"❌ Erreur benchmark: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        benchmark.cleanup()


if __name__ == "__main__":
    main()