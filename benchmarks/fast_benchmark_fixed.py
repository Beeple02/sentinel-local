#!/usr/bin/env python3
"""
Benchmark rapide des detecteurs Sentinel.
Evalue les 3 modeles rapidement avec metriques cles.
"""

import argparse
import csv
import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path

# Imports Sentinel
try:
    from sentinel.io.detectors import (
        MotionDetector, 
        YOLOv8LightDetector, 
        HybridDetector
    )
    from sentinel.core.world import World, Detection
except ImportError as e:
    print(f"[ERROR] Erreur import: {e}")
    print("Installe d'abord sentinel avec: pip install -e .")
    sys.exit(1)

# Types de donnees
@dataclass
class FastBenchmarkMetrics:
    """Metriques de benchmark."""
    model_name: str
    avg_fps: float = 0.0
    avg_latency_ms: float = 0.0
    jitter_ms: float = 0.0
    processed_frames: int = 0
    total_frames: int = 0
    detection_count: int = 0
    detections_per_frame: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    
    # Metriques avancees
    detection_stability: float = 0.0  # Variation du nombre de detections
    target_fps_achieved: bool = False
    target_fps: int = 15
    avg_cpu_percent: float = 0.0  # A implementer avec psutil
    avg_memory_mb: float = 0.0    # A implementer avec psutil

@dataclass
class BenchmarkConfig:
    """Configuration du benchmark."""
    video_path: str
    duration_seconds: int
    models: list[str]
    output_dir: str
    target_fps: int = 15

class FastBenchmark:
    """Benchmark rapide pour evaluer les modeles Sentinel."""
    
    def __init__(self, config: BenchmarkConfig):
        self.config = config
        
        # Creer le dossier de sortie
        os.makedirs(config.output_dir, exist_ok=True)
        
        # Ground truth (optionnel)
        self.ground_truth = self._load_ground_truth()
        
    def _load_ground_truth(self):
        """Charge les annotations ground truth si disponibles."""
        video_name = Path(self.config.video_path).stem
        
        # Chercher dans differents emplacements
        gt_paths = [
            f"./datasets/ground_truth_v2/ostrich_v2_gt_{video_name}.json",
            f"./datasets/ground_truth/{video_name}.json",
            f"./videos/{video_name}_gt.json",
        ]
        
        for gt_path in gt_paths:
            if os.path.exists(gt_path):
                print(f"[OK] Ground truth trouve: {gt_path}")
                with open(gt_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        
        print("[WARN] Aucun ground truth trouve - metriques de precision limitees")
        return None
    
    def _create_detector(self, model_name: str):
        """Cree le detecteur approprie."""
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
                yolo_confidence=0.25,
                yolo_check_interval=30,  # Modifie de 3 a 30 pour performance
                track_timeout=10
            )
        
        else:
            raise ValueError(f"Modele inconnu: {model_name}")
    
    def _extract_ground_truth_for_frame(self, frame_index: int):
        """Extrait ground truth pour une frame specifique."""
        if not self.ground_truth:
            return []
        
        try:
            if "frames" in self.ground_truth:
                # Format new: {"frames": [{...}, ...]}
                frames = self.ground_truth["frames"]
                if frame_index < len(frames):
                    return frames[frame_index].get("detections", [])
                else:
                    return []
            else:
                # Format old: frame index as key
                frame_key = str(frame_index)
                if frame_key in self.ground_truth:
                    return self.ground_truth[frame_key]
                else:
                    return []
        except:
            return []
    
    def _calculate_iou(self, detection: Detection, gt_detection: dict):
        """Calcule IoU entre une detection et ground truth."""
        try:
            # Extraire bounding boxes
            if isinstance(detection, Detection):
                det_box = detection.bbox  # (x, y, w, h)
            else:
                det_box = detection.bbox
            
            gt_box = (
                gt_detection.get("x", 0),
                gt_detection.get("y", 0), 
                gt_detection.get("w", 0),
                gt_detection.get("h", 0)
            )
            
            # Calcul IoU simplifie
            x1 = max(det_box[0], gt_box[0])
            y1 = max(det_box[1], gt_box[1])
            x2 = min(det_box[0] + det_box[2], gt_box[0] + gt_box[2])
            y2 = min(det_box[1] + det_box[3], gt_box[1] + gt_box[3])
            
            if x2 < x1 or y2 < y1:
                return 0.0
            
            intersection = (x2 - x1) * (y2 - y1)
            det_area = det_box[2] * det_box[3]
            gt_area = gt_box[2] * gt_box[3]
            union = det_area + gt_area - intersection
            
            return intersection / union if union > 0 else 0.0
            
        except:
            return 0.0
    
    def _run_single_benchmark(self, model_name: str):
        """Execute le benchmark pour un modele specifique."""
        print(f"[Benchmark] BENCHMARK {model_name.upper()}")
        print("============================================================")
        
        # Initialiser metriques
        metrics = FastBenchmarkMetrics(model_name=model_name, target_fps=self.config.target_fps)
        
        try:
            # Creer detecteur
            detector = self._create_detector(model_name)
            
            # Ouvrir video
            import cv2
            cap = cv2.VideoCapture(self.config.video_path)
            if not cap.isOpened():
                print(f"[ERROR] Erreur ouverture video: {self.config.video_path}")
                return metrics
            
            fps_source = cap.get(cv2.CAP_PROP_FPS)
            target_frames = int(self.config.duration_seconds * fps_source)
            if target_frames <= 0:
                target_frames = int(self.config.duration_seconds * 30)  # Defaut 30 FPS
            
            print(f"[Config] Configuration:")
            print(f"   Video: {Path(self.config.video_path).name}")
            print(f"   Duree: {self.config.duration_seconds}s")
            print(f"   Frames: {target_frames}")
            print(f"   FPS source: {fps_source:.1f}")
            
            # Initialiser suivi
            total_frames = 0
            total_latency = 0.0
            latencies = []
            detection_counts = []
            true_positives = 0
            false_positives = 0
            false_negatives = 0
            
            print("[Info] Warmup...")
            # Warmup: traiter 30 frames
            for _ in range(min(30, target_frames)):
                ret, frame = cap.read()
                if not ret:
                    break
                
                _ = detector.detect(frame)
            
            # Reinitialiser video
            cap.release()
            cap = cv2.VideoCapture(self.config.video_path)
            
            print("[Info] Benchmark en cours...")
            
            # Benchmark principal
            start_time = time.time()
            
            for frame_idx in range(target_frames):
                ret, frame = cap.read()
                if not ret:
                    break
                
                total_frames += 1
                
                # Detection
                det_start = time.time()
                detections = detector.detect(frame)
                det_latency = (time.time() - det_start) * 1000  # ms
                
                total_latency += det_latency
                latencies.append(det_latency)
                detection_counts.append(len(detections))
                
                # Comparer avec ground truth si disponible
                if self.ground_truth:
                    gt_detections = self._extract_ground_truth_for_frame(frame_idx)
                    
                    # True positives (detections correspondant a GT)
                    matched_gt = set()
                    for det in detections:
                        best_iou = 0.0
                        best_gt_idx = -1
                        
                        for gt_idx, gt_det in enumerate(gt_detections):
                            if gt_idx in matched_gt:
                                continue
                            
                            iou = self._calculate_iou(det, gt_det)
                            if iou > 0.5 and iou > best_iou:  # Seuil IoU 0.5
                                best_iou = iou
                                best_gt_idx = gt_idx
                        
                        if best_gt_idx != -1:
                            true_positives += 1
                            matched_gt.add(best_gt_idx)
                    
                    false_positives += max(0, len(detections) - true_positives)
                    false_negatives += max(0, len(gt_detections) - len(matched_gt))
                
                # Afficher progres
                if frame_idx % 30 == 0:
                    current_fps = (frame_idx + 1) / (time.time() - start_time) if (time.time() - start_time) > 0 else 0
                    print(f"   Frame {frame_idx + 1}/{target_frames} - FPS: {current_fps:.1f}")
                
                # Pause pour maintenir frequence cible
                target_frame_time = 1.0 / self.config.target_fps
                elapsed = time.time() - (start_time + total_latency / 1000.0)
                if elapsed < target_frame_time and frame_idx < target_frames - 1:
                    time.sleep(max(0, target_frame_time - elapsed))
            
            end_time = time.time()
            cap.release()
            
            # Calcul metriques finales
            if total_frames == 0:
                print(f"[ERROR] Aucune frame traitee pour {model_name}")
                return metrics
            
            total_time = end_time - start_time
            metrics.total_frames = target_frames
            metrics.processed_frames = total_frames
            metrics.avg_fps = total_frames / total_time if total_time > 0 else 0
            metrics.avg_latency_ms = total_latency / total_frames if total_frames > 0 else 0
            metrics.detection_count = sum(detection_counts)
            metrics.detections_per_frame = metrics.detection_count / total_frames if total_frames > 0 else 0
            
            # Calcul jitter (variation de latence)
            if len(latencies) > 1:
                avg_latency = metrics.avg_latency_ms
                variance = sum((lat - avg_latency) ** 2 for lat in latencies) / len(latencies)
                metrics.jitter_ms = variance ** 0.5  # Ecart-type
            
            # Metriques de precision
            if self.ground_truth:
                if true_positives + false_positives > 0:
                    metrics.precision = true_positives / (true_positives + false_positives)
                if true_positives + false_negatives > 0:
                    metrics.recall = true_positives / (true_positives + false_negatives)
                if metrics.precision + metrics.recall > 0:
                    metrics.f1_score = 2 * (metrics.precision * metrics.recall) / (metrics.precision + metrics.recall)
            
            # Stabilite des detections
            if len(detection_counts) > 1:
                avg_detections = metrics.detections_per_frame
                if avg_detections > 0:
                    variance = sum((count - avg_detections) ** 2 for count in detection_counts) / len(detection_counts)
                    metrics.detection_stability = variance ** 0.5 / avg_detections  # CV normalise
            
            metrics.target_fps_achieved = metrics.avg_fps >= self.config.target_fps
            
            # Affichage resultats
            print(f"\n[Resultats] RESULTATS {model_name.upper()}:")
            print(f"   FPS moyen: {metrics.avg_fps:.1f} ({metrics.target_fps} cible)")
            print(f"   Latence: {metrics.avg_latency_ms:.1f}ms (jitter: {metrics.jitter_ms:.1f}ms)")
            print(f"   Detections/frame: {metrics.detections_per_frame:.2f}")
            print(f"   Precision: {metrics.precision:.3f}, Rappel: {metrics.recall:.3f}, F1: {metrics.f1_score:.3f}")
            print(f"   Stabilite detection: {metrics.detection_stability:.3f}")
            
            return metrics
            
        except Exception as e:
            print(f"[ERROR] Erreur benchmark {model_name}: {e}")
            import traceback
            traceback.print_exc()
            return metrics
    
    def run_all_benchmarks(self):
        """Execute tous les benchmarks."""
        all_metrics = {}
        
        for i, model_name in enumerate(self.config.models):
            metrics = self._run_single_benchmark(model_name)
            all_metrics[model_name] = metrics
            
            # Pause entre benchmarks
            if i < len(self.config.models) - 1:
                print("\n[Pause] Pause 5 secondes...")
                time.sleep(5)
        
        return all_metrics
    
    def save_results(self, all_metrics: dict[str, FastBenchmarkMetrics]):
        """Sauvegarde les resultats."""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        
        # CSV detaille
        csv_path = Path(self.config.output_dir) / f"benchmark_fast_{timestamp}.csv"
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # En-tete
            writer.writerow([
                'model', 'avg_fps', 'target_fps', 'target_fps_achieved',
                'avg_latency_ms', 'jitter_ms', 'processed_frames', 'total_frames',
                'detection_count', 'detections_per_frame', 'precision', 'recall',
                'f1_score', 'detection_stability'
            ])
            
            # Donnees
            for model_name, metrics in all_metrics.items():
                writer.writerow([
                    model_name, metrics.avg_fps, metrics.target_fps,
                    metrics.target_fps_achieved, metrics.avg_latency_ms,
                    metrics.jitter_ms, metrics.processed_frames,
                    metrics.total_frames, metrics.detection_count,
                    metrics.detections_per_frame, metrics.precision,
                    metrics.recall, metrics.f1_score, metrics.detection_stability
                ])
        
        # JSON complet
        json_path = Path(self.config.output_dir) / f"benchmark_fast_{timestamp}.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump({
                'config': asdict(self.config),
                'metrics': {k: asdict(v) for k, v in all_metrics.items()}
            }, f, indent=2)
        
        # Rapport Markdown
        md_path = Path(self.config.output_dir) / f"benchmark_fast_{timestamp}.md"
        self._generate_report(all_metrics, md_path)
        
        print(f"\n[Info] Resultats sauvegardes:")
        print(f"   CSV: {csv_path}")
        print(f"   JSON: {json_path}")
        print(f"   Rapport: {md_path}")
    
    def _generate_report(self, all_metrics: dict[str, FastBenchmarkMetrics], output_path: Path):
        """Genere un rapport Markdown lisible."""
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"# RAPPORT BENCHMARK FAST - Sentinel\n\n")
            
            f.write(f"**Video:** {Path(self.config.video_path).name}\n")
            f.write(f"**Duree:** {self.config.duration_seconds}s\n\n")
            
            f.write("## RESUME DES PERFORMANCES\n\n")
            f.write("| Modele | FPS | Latence | Precision | Rappel | F1 |\n")
            f.write("|--------|-----|---------|-----------|--------|----|\n")
            
            for model_name, metrics in all_metrics.items():
                f.write(f"| {model_name} | {metrics.avg_fps:.1f} | {metrics.avg_latency_ms:.1f}ms | "
                       f"{metrics.precision:.3f} | {metrics.recall:.3f} | {metrics.f1_score:.3f} |\n")
            
            f.write(f"\n## DETAILS PAR MODELE\n\n")
            
            for model_name, metrics in all_metrics.items():
                f.write(f"### {model_name.upper()}\n\n")
                f.write(f"- **FPS moyen:** {metrics.avg_fps:.1f} (cible: {metrics.target_fps})\n")
                f.write(f"- **Latence:** {metrics.avg_latency_ms:.1f}ms ± {metrics.jitter_ms:.1f}ms\n")
                f.write(f"- **Trames traitees:** {metrics.processed_frames}/{metrics.total_frames}\n")
                f.write(f"- **Detections/frame:** {metrics.detections_per_frame:.2f}\n")
                f.write(f"- **Stabilite:** {metrics.detection_stability:.3f}\n")
                
                if self.ground_truth:
                    f.write(f"- **Metriques precision:**\n")
                    f.write(f"  - Precision: {metrics.precision:.3f}, Rappel: {metrics.recall:.3f}, F1: {metrics.f1_score:.3f}\n\n")
            
            f.write("## RECOMMANDATIONS\n\n")
            
            # Meilleur FPS
            best_fps_model = max(all_metrics.items(), key=lambda x: x[1].avg_fps)[0]
            f.write(f"- **Performance:** {best_fps_model.upper()} a le meilleur debit\n")
            
            # Meilleure latence
            best_latency_model = min(all_metrics.items(), key=lambda x: x[1].avg_latency_ms)[0]
            f.write(f"- **Reactivite:** {best_latency_model.upper()} a la meilleure latence\n")
            
            # Meilleur F1 (si ground truth disponible)
            if self.ground_truth:
                best_f1_model = max(all_metrics.items(), key=lambda x: x[1].f1_score)[0]
                f.write(f"- **Precision globale:** {best_f1_model.upper()} a le meilleur F1-score\n")
            
            f.write("\n## CONFIGURATION\n\n")
            f.write(f"- **Detecteurs testes:** {', '.join(all_metrics.keys())}\n")
            f.write(f"- **FPS cible:** {self.config.target_fps}\n")
            f.write(f"- **Dispositif:** CPU (par defaut)\n")

def main():
    parser = argparse.ArgumentParser(description="Benchmark rapide des detecteurs Sentinel")
    parser.add_argument("--video", required=True, help="Chemin vers video MP4")
    parser.add_argument("--duration", type=int, default=60, help="Duree benchmark en secondes")
    parser.add_argument("--models", default="motion,yolo,hybrid", 
                       help="Modeles a evaluer")
    parser.add_argument("--output-dir", default="./benchmark_results",
                       help="Dossier de sortie")
    parser.add_argument("--target-fps", type=int, default=15,
                       help="FPS cible pour streaming")
    
    args = parser.parse_args()
    
    # Verifier fichier video
    if not os.path.exists(args.video):
        print(f"[ERROR] Fichier video non trouve: {args.video}")
        sys.exit(1)
    
    # Creer configuration
    config = BenchmarkConfig(
        video_path=args.video,
        duration_seconds=args.duration,
        models=args.models.split(","),
        output_dir=args.output_dir,
        target_fps=args.target_fps
    )
    
    # Creer benchmark
    benchmark = FastBenchmark(config)
    
    # Executer benchmark
    try:
        print("[START] LANCEMENT BENCHMARK FAST")
        print("============================================================")
        
        results = benchmark.run_all_benchmarks()
        
        if results:
            benchmark.save_results(results)
            
            # Resume final
            print("\n" + "[SUMMARY]"*5)
            print("BENCHMARK FAST TERMINE!")
            print("[SUMMARY]"*5)
            
            for model_name, metrics in results.items():
                status = "[OK]" if metrics.avg_fps >= config.target_fps else "[WARN]"
                print(f"{status} {model_name:8s} | FPS: {metrics.avg_fps:5.1f} | Latence: {metrics.avg_latency_ms:6.1f}ms | F1: {metrics.f1_score:.3f}")
        
        else:
            print("[ERROR] Aucune metrique generee")
            sys.exit(1)
            
    except Exception as e:
        print(f"[ERROR] Erreur benchmark: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()