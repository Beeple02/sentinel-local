#!/usr/bin/env python3
"""
SLOW BENCHMARK pour Sentinel - Benchmark complet et approfondi
Evaluation exhaustive des modeles sur plusieurs scenarios.

Usage:
    python -m benchmarks.slow_benchmark --scenario all --duration 300
"""

import argparse
import csv
import json
import os
import sys
import time
from dataclasses import dataclass, asdict, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import numpy as np
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    print("[WARN]  psutil non installe - metriques CPU/memoire limitees")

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
    print(f"[ERROR] Erreur import: {e}")
    print("Installe d'abord sentinel avec: pip install -e .")
    sys.exit(1)


@dataclass
class Scenario:
    """Scenario de test specifique."""
    name: str
    description: str
    video_path: str
    duration_seconds: int
    ground_truth_path: Optional[str] = None
    difficulty: str = "medium"  # easy, medium, hard
    characteristics: List[str] = field(default_factory=list)  # ["low_light", "occlusion", "multiple_persons"]


@dataclass
class ComprehensiveMetrics:
    """Metriques completes de benchmark."""
    # Identification
    model_name: str
    scenario_name: str
    timestamp: str
    
    # Performance temporelle
    total_frames: int
    processed_frames: int
    total_time: float
    avg_fps: float
    fps_5th: float  # 5eme percentile (pire cas)
    fps_95th: float  # 95eme percentile (meilleur cas)
    avg_latency_ms: float
    latency_std_ms: float
    latency_95th_ms: float  # Pire latence (95eme percentile)
    frame_times: List[float] = field(default_factory=list)
    
    # Precision detection
    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    average_precision: float = 0.0  # AP
    iou_thresholds: Dict[float, float] = field(default_factory=dict)  # IoU vs Recall
    
    # Qualite detection
    detection_confidence_avg: float = 0.0
    detection_confidence_std: float = 0.0
    detection_size_avg: float = 0.0  # Taille moyenne bbox
    detection_size_std: float = 0.0
    detection_stability: float = 0.0  # Variation temporelle
    
    # Ressources systeme
    cpu_usage_avg: float = 0.0
    cpu_usage_peak: float = 0.0
    memory_usage_avg_mb: float = 0.0
    memory_usage_peak_mb: float = 0.0
    gpu_memory_avg_mb: float = 0.0  # Si GPU disponible
    
    # Metriques avancees
    tracking_accuracy: float = 0.0  # Pour modeles avec tracking
    reidentification_rate: float = 0.0
    drift_distance_px: float = 0.0  # Derive des tracks
    false_positive_types: Dict[str, int] = field(default_factory=dict)  # Categorie FP
    false_negative_causes: Dict[str, int] = field(default_factory=dict)  # Causes FN
    
    # Images metriques
    precision_recall_curve: Optional[List[Tuple[float, float]]] = None
    latency_distribution: Optional[List[float]] = None
    detection_timeline: Optional[List[int]] = None


@dataclass
class BenchmarkConfig:
    """Configuration du benchmark complet."""
    scenarios: List[Scenario]
    models: List[str]  # "motion", "yolo", "hybrid"
    output_dir: str = "./benchmark_results_comprehensive"
    enable_advanced_metrics: bool = True
    save_detailed_logs: bool = True
    video_buffer_size: int = 10  # Frames a bufferiser
    
    def __post_init__(self):
        # Creer les dossiers de sortie
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "logs"), exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "plots"), exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "videos"), exist_ok=True)


class ComprehensiveBenchmark:
    """Benchmark complet et approfondi pour Sentinel."""
    
    def __init__(self, config: BenchmarkConfig):
        self.config = config
        self.process = psutil.Process(os.getpid()) if PSUTIL_AVAILABLE else None
        
    def _create_detector(self, model_name: str):
        """Cree le detecteur approprie avec profiling."""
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
                yolo_check_interval=30,
                track_timeout=20
            )
        
        else:
            raise ValueError(f"Modele inconnu: {model_name}")
    
    def _load_ground_truth(self, scenario: Scenario) -> Optional[Dict]:
        """Charge ground truth pour un scenario."""
        gt_path = scenario.ground_truth_path
        
        # Chercher automatiquement si non specifie
        if not gt_path:
            video_stem = Path(scenario.video_path).stem
            search_paths = [
                f"../datasets/ground_truth_v2/ostrich_v2_gt_{video_stem}.json",
                f"../datasets/ground_truth/ostrich_gt_{video_stem}.json",
                f"../datasets/ground_truth_full/ostrich_gt_{video_stem}.json",
                f"../datasets/scenarios/{scenario.name}/ground_truth.json"
            ]
            
            for path in search_paths:
                if os.path.exists(path):
                    gt_path = path
                    break
        
        if gt_path and os.path.exists(gt_path):
            print(f"[OK] Ground truth trouve: {gt_path}")
            with open(gt_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        print(f"[WARN]  Aucun ground truth pour {scenario.name}")
        return None
    
    def _calculate_iou(self, box1, box2):
        """Calcule IoU entre deux bounding boxes [x, y, w, h]."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[0] + box1[2], box2[0] + box2[2])
        y2 = min(box1[1] + box1[3], box2[1] + box2[3])
        
        if x2 <= x1 or y2 <= y1:
            return 0.0
        
        intersection = (x2 - x1) * (y2 - y1)
        area1 = box1[2] * box1[3]
        area2 = box2[2] * box2[3]
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def _evaluate_detection_quality(
        self,
        detections: List[Detection],
        ground_truth: List[Dict],
        iou_thresholds: List[float] = [0.25, 0.5, 0.75]
    ) -> Tuple[int, int, int, Dict[float, float]]:
        """Evaluation approfondie de la qualite des detections."""
        if not ground_truth:
            return 0, len(detections), 0, {}
        
        # Convertir detections en format bbox
        det_boxes = []
        for det in detections:
            det_boxes.append({
                "bbox": [det.x - det.width/2, det.y - det.height/2, det.width, det.height],
                "confidence": det.confidence
            })
        
        # Convertir ground truth
        gt_boxes = []
        for gt in ground_truth:
            gt_boxes.append(gt.get("bbox", [0, 0, 0, 0]))
        
        # Calculer AP pour differents seuils IoU
        iou_metrics = {}
        
        for iou_thresh in iou_thresholds:
            # Matching avec seuil IoU
            matched_gt = set()
            
            # Trier detections par confiance
            sorted_detections = sorted(det_boxes, key=lambda x: x["confidence"], reverse=True)
            
            tp, fp = 0, 0
            
            for det in sorted_detections:
                best_iou = 0.0
                best_gt_idx = -1
                
                for gt_idx, gt_box in enumerate(gt_boxes):
                    if gt_idx in matched_gt:
                        continue
                    
                    iou = self._calculate_iou(det["bbox"], gt_box)
                    if iou > best_iou:
                        best_iou = iou
                        best_gt_idx = gt_idx
                
                if best_iou >= iou_thresh and best_gt_idx not in matched_gt:
                    tp += 1
                    matched_gt.add(best_gt_idx)
                else:
                    fp += 1
            
            fn = len(gt_boxes) - len(matched_gt)
            iou_metrics[iou_thresh] = {
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": tp / (tp + fp) if (tp + fp) > 0 else 0,
                "recall": tp / (tp + fn) if (tp + fn) > 0 else 0
            }
        
        # Pour le seuil IoU 0.5 (standard)
        metrics_05 = iou_metrics.get(0.5, {})
        tp = metrics_05.get("tp", 0)
        fp = metrics_05.get("fp", 0)
        fn = metrics_05.get("fn", 0)
        
        return tp, fp, fn, iou_metrics
    
    def _analyze_false_positives(
        self,
        detections: List[Detection],
        ground_truth: List[Dict],
        frame: np.ndarray
    ) -> Dict[str, int]:
        """Analyse les causes des faux positifs."""
        fp_types = {
            "background_motion": 0,
            "shadow": 0,
            "reflection": 0,
            "vegetation": 0,
            "animal": 0,
            "vehicle": 0,
            "other": 0
        }
        
        if not detections or not ground_truth:
            return fp_types
        
        # Pour chaque detection non matchee
        for det in detections:
            det_box = [det.x - det.width/2, det.y - det.height/2, det.width, det.height]
            
            # Verifier si match avec ground truth
            matched = False
            for gt in ground_truth:
                gt_box = gt.get("bbox", [0, 0, 0, 0])
                if self._calculate_iou(det_box, gt_box) >= 0.5:
                    matched = True
                    break
            
            if not matched:
                # Analyser la region
                x, y, w, h = [int(v) for v in det_box]
                x = max(0, x)
                y = max(0, y)
                w = min(w, frame.shape[1] - x)
                h = min(h, frame.shape[0] - y)
                
                if w > 0 and h > 0:
                    roi = frame[y:y+h, x:x+w]
                    
                    # Analyse simple basee sur couleur/texture
                    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                    std_dev = np.std(gray)
                    
                    if std_dev < 10:
                        fp_types["background_motion"] += 1
                    elif det.confidence < 0.3:
                        fp_types["shadow"] += 1
                    else:
                        fp_types["other"] += 1
        
        return fp_types
    
    def _collect_system_metrics(self) -> Tuple[float, float, float, float]:
        """Collecte les metriques systeme."""
        if not self.process:
            return 0.0, 0.0, 0.0, 0.0
        
        try:
            cpu_percent = self.process.cpu_percent(interval=0.1)
            memory_info = self.process.memory_info()
            memory_mb = memory_info.rss / 1024 / 1024
            
            return cpu_percent, cpu_percent, memory_mb, memory_mb
        except:
            return 0.0, 0.0, 0.0, 0.0
    
    def run_scenario_benchmark(
        self,
        scenario: Scenario,
        model_name: str
    ) -> ComprehensiveMetrics:
        """Execute le benchmark pour un scenario et modele."""
        print(f"\n{'='*70}")
        print(f"[TEST] SCENARIO: {scenario.name.upper()} | MODELE: {model_name.upper()}")
        print(f"{'='*70}")
        print(f"[NOTE] {scenario.description}")
        print(f"[TARGET] Difficulte: {scenario.difficulty}")
        print(f"[FIND] Caracteristiques: {', '.join(scenario.characteristics)}")
        
        # Initialisation
        detector = self._create_detector(model_name)
        ground_truth = self._load_ground_truth(scenario)
        
        # Ouvrir video
        cap = cv2.VideoCapture(scenario.video_path)
        if not cap.isOpened():
            print(f"[ERROR] Erreur ouverture video: {scenario.video_path}")
            return None
        
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(fps * scenario.duration_seconds)
        
        print(f"[METRICS] Configuration technique:")
        print(f"   Frames totales: {total_frames}")
        print(f"   FPS source: {fps}")
        print(f"   Duree: {scenario.duration_seconds}s")
        
        # Buffer pour metriques
        frame_times = []
        detection_counts = []
        detection_confidences = []
        detection_sizes = []
        system_metrics = []  # (cpu, memory)
        
        # Metriques de precision accumulees
        tp_total, fp_total, fn_total = 0, 0, 0
        iou_metrics_accumulated = {}
        
        # Pour timeline des detections
        detection_timeline = []
        
        print("\n[WARMUP] Phase de warmup...")
        warmup_frames = min(30, total_frames // 10)
        for _ in range(warmup_frames):
            ret, frame = cap.read()
            if not ret:
                break
            detector.detect(frame)
        
        # Reinitialiser
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        
        print("[BENCHMARK] Benchmark principal en cours...")
        start_time = time.time()
        
        frame_idx = 0
        while frame_idx < total_frames:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Metriques systeme avant traitement
            cpu_before, _, memory_before, _ = self._collect_system_metrics()
            
            # Detection
            frame_start = time.time()
            detections = detector.detect(frame)
            frame_time = (time.time() - frame_start) * 1000  # ms
            
            # Metriques systeme apres traitement
            cpu_after, _, memory_after, _ = self._collect_system_metrics()
            
            # Collecter metriques temporelles
            frame_times.append(frame_time)
            detection_counts.append(len(detections))
            detection_timeline.append(len(detections))
            
            # Qualite des detections
            if detections:
                confidences = [d.confidence for d in detections]
                sizes = [d.width * d.height for d in detections]
                
                detection_confidences.extend(confidences)
                detection_sizes.extend(sizes)
            
            # Evaluation precision
            if ground_truth:
                frame_key = f"frame_{frame_idx:06d}"
                gt_frame_data = ground_truth.get("frames", {}).get(frame_key, [])
                
                tp, fp, fn, iou_metrics = self._evaluate_detection_quality(
                    detections, gt_frame_data
                )
                
                tp_total += tp
                fp_total += fp
                fn_total += fn
                
                # Accumuler metriques IoU
                for iou_thresh, metrics in iou_metrics.items():
                    if iou_thresh not in iou_metrics_accumulated:
                        iou_metrics_accumulated[iou_thresh] = {
                            "tp": 0, "fp": 0, "fn": 0,
                            "precision_sum": 0.0, "recall_sum": 0.0, "count": 0
                        }
                    
                    acc = iou_metrics_accumulated[iou_thresh]
                    acc["tp"] += metrics["tp"]
                    acc["fp"] += metrics["fp"]
                    acc["fn"] += metrics["fn"]
                    acc["precision_sum"] += metrics["precision"]
                    acc["recall_sum"] += metrics["recall"]
                    acc["count"] += 1
            
            # Metriques systeme
            avg_cpu = (cpu_before + cpu_after) / 2
            avg_memory = (memory_before + memory_after) / 2
            system_metrics.append((avg_cpu, avg_memory))
            
            frame_idx += 1
            
            # Affichage progression
            if frame_idx % (fps * 5) == 0:  # Toutes les 5 secondes
                elapsed = time.time() - start_time
                current_fps = frame_idx / elapsed
                progress = (frame_idx / total_frames) * 100
                
                print(f"   {progress:5.1f}% | Frame {frame_idx:5d}/{total_frames} | "
                      f"FPS: {current_fps:5.1f} | Latence: {frame_time:5.1f}ms")
        
        total_time = time.time() - start_time
        
        # Calcul metriques finales
        processed_frames = len(frame_times)
        
        if processed_frames == 0:
            print(f"[ERROR] Aucune frame traitee pour {model_name}")
            cap.release()
            return None
        
        # Metriques temporelles
        fps_values = [1000 / t for t in frame_times if t > 0]
        avg_fps = np.mean(fps_values) if fps_values else 0
        fps_5th = np.percentile(fps_values, 5) if fps_values else 0
        fps_95th = np.percentile(fps_values, 95) if fps_values else 0
        
        avg_latency = np.mean(frame_times)
        latency_std = np.std(frame_times)
        latency_95th = np.percentile(frame_times, 95)
        
        # Metriques de precision
        precision = tp_total / (tp_total + fp_total) if (tp_total + fp_total) > 0 else 0
        recall = tp_total / (tp_total + fn_total) if (tp_total + fn_total) > 0 else 0
        f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        # Calcul AP (Average Precision)
        ap = 0.0
        if iou_metrics_accumulated:
            # AP a IoU 0.5
            metrics_05 = iou_metrics_accumulated.get(0.5, {})
            if metrics_05.get("count", 0) > 0:
                ap = metrics_05.get("precision_sum", 0) / metrics_05.get("count", 0)
        
        # Metriques qualite
        detection_stability = np.std(detection_counts) / np.mean(detection_counts) if np.mean(detection_counts) > 0 else 0
        confidence_avg = np.mean(detection_confidences) if detection_confidences else 0
        confidence_std = np.std(detection_confidences) if detection_confidences else 0
        size_avg = np.mean(detection_sizes) if detection_sizes else 0
        size_std = np.std(detection_sizes) if detection_sizes else 0
        
        # Metriques systeme
        cpu_avg = np.mean([m[0] for m in system_metrics]) if system_metrics else 0
        cpu_peak = np.max([m[0] for m in system_metrics]) if system_metrics else 0
        memory_avg = np.mean([m[1] for m in system_metrics]) if system_metrics else 0
        memory_peak = np.max([m[1] for m in system_metrics]) if system_metrics else 0
        
        # Creer metriques completes
        metrics = ComprehensiveMetrics(
            model_name=model_name,
            scenario_name=scenario.name,
            timestamp=datetime.now().isoformat(),
            total_frames=total_frames,
            processed_frames=processed_frames,
            total_time=total_time,
            avg_fps=avg_fps,
            fps_5th=fps_5th,
            fps_95th=fps_95th,
            avg_latency_ms=avg_latency,
            latency_std_ms=latency_std,
            latency_95th_ms=latency_95th,
            frame_times=frame_times,
            true_positives=tp_total,
            false_positives=fp_total,
            false_negatives=fn_total,
            precision=precision,
            recall=recall,
            f1_score=f1_score,
            average_precision=ap,
            iou_thresholds={k: v.get("precision", 0) for k, v in iou_metrics_accumulated.items()},
            detection_confidence_avg=confidence_avg,
            detection_confidence_std=confidence_std,
            detection_size_avg=size_avg,
            detection_size_std=size_std,
            detection_stability=detection_stability,
            cpu_usage_avg=cpu_avg,
            cpu_usage_peak=cpu_peak,
            memory_usage_avg_mb=memory_avg,
            memory_usage_peak_mb=memory_peak,
            detection_timeline=detection_timeline
        )
        
        # Affichage resultats
        print(f"\n[METRICS] RESULTATS DETAILLES:")
        print(f"   Performance:")
        print(f"     • FPS moyen: {avg_fps:.1f} (5-95%: {fps_5th:.1f}-{fps_95th:.1f})")
        print(f"     • Latence: {avg_latency:.1f}ms ± {latency_std:.1f}ms")
        print(f"     • Pire latence: {latency_95th:.1f}ms")
        
        print(f"   Precision:")
        print(f"     • TP: {tp_total}, FP: {fp_total}, FN: {fn_total}")
        print(f"     • Precision: {precision:.4f}, Rappel: {recall:.4f}")
        print(f"     • F1-score: {f1_score:.4f}, AP@0.5: {ap:.4f}")
        
        print(f"   Qualite detection:")
        print(f"     • Confiance moyenne: {confidence_avg:.3f} ± {confidence_std:.3f}")
        print(f"     • Taille moyenne bbox: {size_avg:.1f} px²")
        print(f"     • Stabilite: {detection_stability:.3f}")
        
        print(f"   Ressources:")
        print(f"     • CPU: {cpu_avg:.1f}% (pic: {cpu_peak:.1f}%)")
        print(f"     • Memoire: {memory_avg:.1f} MB (pic: {memory_peak:.1f} MB)")
        
        cap.release()
        return metrics
    
    def run_comprehensive_benchmark(self) -> Dict[str, Dict[str, ComprehensiveMetrics]]:
        """Execute tous les benchmarks complets."""
        all_results = {}
        
        for scenario in self.config.scenarios:
            print(f"\n{'[START]'*30}")
            print(f"SCENARIO: {scenario.name}")
            print(f"{'[START]'*30}")
            
            scenario_results = {}
            
            for model in self.config.models:
                print(f"\n{'->'*50}")
                print(f"  TEST {model.upper()} sur {scenario.name}")
                print(f"{'->'*50}")
                
                metrics = self.run_scenario_benchmark(scenario, model)
                if metrics:
                    scenario_results[model] = metrics
                
                # Pause entre tests
                if model != self.config.models[-1]:
                    print("\n[WAIT] Pause 10 secondes entre tests...")
                    time.sleep(10)
            
            all_results[scenario.name] = scenario_results
            
            # Pause entre scenarios
            if scenario != self.config.scenarios[-1]:
                print("\n[PAUSE] Pause 30 secondes entre scenarios...")
                time.sleep(30)
        
        return all_results
    
    def save_comprehensive_results(self, all_results: Dict[str, Dict[str, ComprehensiveMetrics]]):
        """Sauvegarde les resultats complets."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_dir = self.config.output_dir
        
        # 1. Sauvegarde JSON complete
        json_path = os.path.join(base_dir, f"benchmark_comprehensive_{timestamp}.json")
        results_dict = {
            "timestamp": timestamp,
            "config": asdict(self.config),
            "results": {}
        }
        
        for scenario_name, scenario_results in all_results.items():
            results_dict["results"][scenario_name] = {}
            for model_name, metrics in scenario_results.items():
                # Convertir en dict, gerer les champs complexes
                metrics_dict = asdict(metrics)
                # Nettoyer les listes longues pour JSON
                if "frame_times" in metrics_dict and len(metrics_dict["frame_times"]) > 1000:
                    metrics_dict["frame_times"] = "REMOVED_FOR_SIZE"
                if "detection_timeline" in metrics_dict and len(metrics_dict["detection_timeline"]) > 1000:
                    metrics_dict["detection_timeline"] = "REMOVED_FOR_SIZE"
                
                results_dict["results"][scenario_name][model_name] = metrics_dict
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(results_dict, f, indent=2, default=str)
        
        # 2. CSV agrege pour analyse
        csv_path = os.path.join(base_dir, f"benchmark_summary_{timestamp}.csv")
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # En-tete
            writer.writerow([
                "scenario", "model", "difficulty", "total_frames", "processed_frames",
                "avg_fps", "fps_5th", "fps_95th", "avg_latency_ms", "latency_95th_ms",
                "precision", "recall", "f1_score", "average_precision",
                "detection_stability", "cpu_avg", "memory_avg_mb"
            ])
            
            # Donnees
            for scenario_name, scenario_results in all_results.items():
                for model_name, metrics in scenario_results.items():
                    writer.writerow([
                        scenario_name, model_name, 
                        next((s.difficulty for s in self.config.scenarios if s.name == scenario_name), "unknown"),
                        metrics.total_frames, metrics.processed_frames,
                        metrics.avg_fps, metrics.fps_5th, metrics.fps_95th,
                        metrics.avg_latency_ms, metrics.latency_95th_ms,
                        metrics.precision, metrics.recall, metrics.f1_score, metrics.average_precision,
                        metrics.detection_stability, metrics.cpu_usage_avg, metrics.memory_usage_avg_mb
                    ])
        
        # 3. Rapport executif
        report_path = os.path.join(base_dir, f"benchmark_report_{timestamp}.md")
        self._generate_executive_report(report_path, all_results, timestamp)
        
        print(f"\n[SAVE] Resultats sauvegardes:")
        print(f"   JSON complet: {json_path}")
        print(f"   CSV resume: {csv_path}")
        print(f"   Rapport: {report_path}")
    
    def _generate_executive_report(
        self, 
        path: str, 
        results: Dict[str, Dict[str, ComprehensiveMetrics]],
        timestamp: str
    ):
        """Genere un rapport executif."""
        with open(path, 'w', encoding='utf-8') as f:
            f.write("# [METRICS] RAPPORT EXECUTIF - Benchmark Complet Sentinel\n\n")
            f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"**Scenarios testes:** {len(results)}\n")
            f.write(f"**Modeles evalues:** {len(self.config.models)}\n\n")
            
            f.write("## [WINNER] CLASSEMENT GENERAL\n\n")
            
            # Calculer scores globaux
            model_scores = {}
            for scenario_name, scenario_results in results.items():
                for model_name, metrics in scenario_results.items():
                    if model_name not in model_scores:
                        model_scores[model_name] = {
                            "fps_score": 0,
                            "f1_score": 0,
                            "stability_score": 0,
                            "count": 0
                        }
                    
                    score = model_scores[model_name]
                    score["fps_score"] += metrics.avg_fps / 15  # Normalise par 15 FPS target
                    score["f1_score"] += metrics.f1_score
                    score["stability_score"] += 1 - metrics.detection_stability
                    score["count"] += 1
            
            # Calculer score composite
            composite_scores = {}
            for model, scores in model_scores.items():
                if scores["count"] > 0:
                    composite = (
                        0.4 * (scores["fps_score"] / scores["count"]) +  # Performance 40%
                        0.4 * (scores["f1_score"] / scores["count"]) +   # Precision 40%
                        0.2 * (scores["stability_score"] / scores["count"])  # Stabilite 20%
                    )
                    composite_scores[model] = composite
            
            # Tableau classement
            f.write("| Modele | Score Composite | FPS Moyen | F1 Moyen | Recommandation |\n")
            f.write("|--------|----------------|-----------|----------|----------------|\n")
            
            sorted_models = sorted(composite_scores.items(), key=lambda x: x[1], reverse=True)
            for i, (model, score) in enumerate(sorted_models):
                # Calculer moyennes
                avg_fps = 0
                avg_f1 = 0
                count = 0
                
                for scenario_results in results.values():
                    if model in scenario_results:
                        avg_fps += scenario_results[model].avg_fps
                        avg_f1 += scenario_results[model].f1_score
                        count += 1
                
                if count > 0:
                    avg_fps /= count
                    avg_f1 /= count
                
                # Recommandation
                recommendation = ""
                if i == 0:
                    recommendation = "[WINNER] **MEILLEUR PERFORMANT**"
                elif avg_fps >= 15 and avg_f1 >= 0.7:
                    recommendation = "[OK] **TRES BON**"
                elif avg_fps >= 10:
                    recommendation = "[WARN] **ACCEPTABLE**"
                else:
                    recommendation = "[ERROR] **INSUFFISANT**"
                
                f.write(f"| {model} | {score:.3f} | {avg_fps:.1f} | {avg_f1:.3f} | {recommendation} |\n")
            
            f.write("\n## [CHART] DETAILS PAR SCENARIO\n\n")
            
            for scenario_name, scenario_results in results.items():
                f.write(f"### {scenario_name.upper()}\n\n")
                
                f.write("| Metrique | " + " | ".join(scenario_results.keys()) + " |\n")
                f.write("|----------|" + "---|" * len(scenario_results) + "\n")
                
                # FPS
                f.write("| FPS Moyen | ")
                for model in scenario_results.keys():
                    f.write(f"{scenario_results[model].avg_fps:.1f} | ")
                f.write("\n")
                
                # F1 Score
                f.write("| F1 Score | ")
                for model in scenario_results.keys():
                    f.write(f"{scenario_results[model].f1_score:.3f} | ")
                f.write("\n")
                
                # Latence
                f.write("| Latence (ms) | ")
                for model in scenario_results.keys():
                    f.write(f"{scenario_results[model].avg_latency_ms:.1f} | ")
                f.write("\n")
                
                # CPU Usage
                f.write("| CPU (%) | ")
                for model in scenario_results.keys():
                    f.write(f"{scenario_results[model].cpu_usage_avg:.1f} | ")
                f.write("\n\n")
            
            f.write("## [TARGET] RECOMMANDATIONS DETAILLEES\n\n")
            
            # Analyse par use case
            f.write("### Pour la surveillance en temps reel (FPS > 15):\n\n")
            fast_models = []
            for model in composite_scores:
                avg_fps = 0
                count = 0
                for scenario_results in results.values():
                    if model in scenario_results:
                        avg_fps += scenario_results[model].avg_fps
                        count += 1
                
                if count > 0 and (avg_fps / count) >= 15:
                    fast_models.append(model)
            
            if fast_models:
                f.write(f"- Modeles adaptes: {', '.join(fast_models)}\n")
            else:
                f.write("- Aucun modele n'atteint 15 FPS de facon constante\n")
            
            f.write("\n### Pour la precision maximale (F1 > 0.8):\n\n")
            precise_models = []
            for model in composite_scores:
                avg_f1 = 0
                count = 0
                for scenario_results in results.values():
                    if model in scenario_results:
                        avg_f1 += scenario_results[model].f1_score
                        count += 1
                
                if count > 0 and (avg_f1 / count) >= 0.8:
                    precise_models.append(model)
            
            if precise_models:
                f.write(f"- Modeles adaptes: {', '.join(precise_models)}\n")
            else:
                f.write("- Aucun modele n'atteint F1 > 0.8 de facon constante\n")
            
            f.write("\n### Pour les ressources limitees (CPU < 50%):\n\n")
            efficient_models = []
            for model in composite_scores:
                avg_cpu = 0
                count = 0
                for scenario_results in results.values():
                    if model in scenario_results:
                        avg_cpu += scenario_results[model].cpu_usage_avg
                        count += 1
                
                if count > 0 and (avg_cpu / count) < 50:
                    efficient_models.append(model)
            
            if efficient_models:
                f.write(f"- Modeles adaptes: {', '.join(efficient_models)}\n")
            else:
                f.write("- Tous les modeles utilisent > 50% CPU en moyenne\n")
            
            f.write("\n## 🔮 CONCLUSION\n\n")
            
            best_model = sorted_models[0][0] if sorted_models else "AUCUN"
            f.write(f"Le modele **{best_model.upper()}** offre le meilleur compromis performance/precision.\n\n")
            
            f.write("**Recommandation finale:**\n")
            f.write(f"1. Pour la plupart des applications: **{best_model}**\n")
            
            if len(sorted_models) > 1:
                second_model = sorted_models[1][0]
                f.write(f"2. Alternative: **{second_model}**\n")
            
            f.write("\n---\n")
            f.write("*Rapport genere automatiquement par Sentinel Benchmark Suite*\n")


def create_default_scenarios(videos_dir: str = "./videos") -> List[Scenario]:
    """Cree les scenarios par defaut."""
    scenarios = [
        Scenario(
            name="simple_walking",
            description="Personne marchant lentement, fond uniforme",
            video_path=os.path.join(videos_dir, "simple_walking.mp4"),
            duration_seconds=120,
            difficulty="easy",
            characteristics=["single_person", "uniform_background", "good_lighting"]
        ),
        Scenario(
            name="multiple_persons",
            description="Plusieurs personnes interagissant",
            video_path=os.path.join(videos_dir, "multiple_persons.mp4"),
            duration_seconds=180,
            difficulty="medium",
            characteristics=["multiple_persons", "interactions", "partial_occlusions"]
        ),
        Scenario(
            name="low_light",
            description="Scene faiblement eclairee",
            video_path=os.path.join(videos_dir, "low_light.mp4"),
            duration_seconds=90,
            difficulty="hard",
            characteristics=["low_light", "noise", "shadow"]
        ),
        Scenario(
            name="dynamic_background",
            description="Fond dynamique (arbres, drapeaux)",
            video_path=os.path.join(videos_dir, "dynamic_background.mp4"),
            duration_seconds=150,
            difficulty="hard",
            characteristics=["moving_background", "false_positives_risk", "vegetation"]
        ),
        Scenario(
            name="occlusion_test",
            description="Occlusions partielles et totales",
            video_path=os.path.join(videos_dir, "occlusion_test.mp4"),
            duration_seconds=120,
            difficulty="hard",
            characteristics=["occlusions", "reappearances", "tracking_challenge"]
        )
    ]
    
    # Filtrer les scenarios sans video
    return [s for s in scenarios if os.path.exists(s.video_path)]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark complet Sentinel")
    parser.add_argument("--videos-dir", default="./videos", help="Dossier contenant les videos de test")
    parser.add_argument("--duration", type=int, default=300, help="Duree max par scenario (secondes)")
    parser.add_argument("--models", nargs="+", default=["motion", "yolo", "hybrid"], 
                       help="Modeles a evaluer")
    parser.add_argument("--scenario", choices=["all", "simple", "complex"], default="all",
                       help="Type de scenario")
    parser.add_argument("--output-dir", default="./benchmark_results_comprehensive", 
                       help="Dossier de sortie")
    
    args = parser.parse_args(argv)
    
    # Creer scenarios
    all_scenarios = create_default_scenarios(args.videos_dir)
    
    if not all_scenarios:
        print("[ERROR] Aucune video de test trouvee dans:", args.videos_dir)
        print("   Place tes videos MP4 dans ce dossier ou utilise --videos-dir")
        sys.exit(1)
    
    # Filtrer scenarios
    if args.scenario == "simple":
        scenarios = [s for s in all_scenarios if s.difficulty in ["easy", "medium"]]
    elif args.scenario == "complex":
        scenarios = [s for s in all_scenarios if s.difficulty == "hard"]
    else:
        scenarios = all_scenarios
    
    # Ajuster duree
    for scenario in scenarios:
        scenario.duration_seconds = min(scenario.duration_seconds, args.duration)
    
    print(f"[START] LANCEMENT BENCHMARK COMPLET")
    print(f"   Scenarios: {len(scenarios)}")
    print(f"   Modeles: {len(args.models)}")
    print(f"   Duree estimee: {len(scenarios) * len(args.models) * args.duration / 60:.1f} minutes")
    print("="*70)
    
    # Configuration
    config = BenchmarkConfig(
        scenarios=scenarios,
        models=args.models,
        output_dir=args.output_dir
    )
    
    # Executer benchmark
    benchmark = ComprehensiveBenchmark(config)
    
    try:
        all_results = benchmark.run_comprehensive_benchmark()
        
        if all_results:
            benchmark.save_comprehensive_results(all_results)
            
            # Resume final
            print("\n" + "[TARGET]"*35)
            print("BENCHMARK COMPLET TERMINE!")
            print("[TARGET]"*35)
            
            total_tests = sum(len(r) for r in all_results.values())
            print(f"[METRICS] {total_tests} tests effectues avec succes")
            
        else:
            print("[ERROR] Aucun resultat genere")
    
    except Exception as e:
        print(f"[ERROR] Erreur critique: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()