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
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None

# Imports Sentinel
try:
    from sentinel.core.world import Detection
    from sentinel.io.detectors import HybridDetector, MotionDetector, YOLOv8LightDetector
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

    # Metriques ground truth (format Ostrich v2)
    gt_frames_evaluated: int = 0
    gt_detections: int = 0
    true_positives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    iou_threshold: float = 0.5

    # Metriques avancees
    detection_stability: float = 0.0  # Variation du nombre de detections
    target_fps_achieved: bool = False
    target_fps: int = 15
    avg_cpu_percent: float = 0.0  # Process CPU when psutil is available
    avg_memory_mb: float = 0.0  # Process RSS when psutil is available


@dataclass
class BenchmarkConfig:
    """Configuration du benchmark."""

    video_path: str
    duration_seconds: int
    models: list[str]
    output_dir: str
    target_fps: int = 15
    ground_truth_path: str | None = None
    iou_threshold: float = 0.5


# Alias conserve pour les anciens scripts qui importaient BenchmarkMetrics.
BenchmarkMetrics = FastBenchmarkMetrics


class FastBenchmark:
    """Benchmark rapide pour evaluer les modeles Sentinel."""

    def __init__(self, config: BenchmarkConfig):
        self.config = config

        # Creer le dossier de sortie
        os.makedirs(config.output_dir, exist_ok=True)

        # Ground truth (optionnel)
        self.ground_truth = self._load_ground_truth(config.ground_truth_path)

    def _load_ground_truth(self, explicit_path: str | None = None):
        """Charge les annotations ground truth si disponibles.

        Le format Ostrich v2 stocke les frames dans un dictionnaire
        ``{"frames": {"frame_000208": [{"bbox": [x, y, w, h]}, ...]}}``.
        Les anciens formats (liste ou index de frame en cle) restent acceptes.
        """
        video_name = Path(self.config.video_path).stem
        project_root = Path(__file__).resolve().parents[1]

        if explicit_path:
            gt_paths = [Path(explicit_path)]
        else:
            # Chercher a la fois depuis le repertoire courant et depuis la racine
            gt_paths = []
            for base in (Path.cwd(), project_root):
                gt_paths.extend(
                    [
                        base / "datasets" / "ground_truth_v2" / f"ostrich_v2_gt_{video_name}.json",
                        base / "datasets" / "ground_truth" / f"{video_name}.json",
                        base / "videos" / f"{video_name}_gt.json",
                    ]
                )

        seen = set()
        for gt_path in gt_paths:
            gt_path = gt_path.resolve()
            if gt_path in seen:
                continue
            seen.add(gt_path)
            if not gt_path.is_file():
                continue

            try:
                with open(gt_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, json.JSONDecodeError) as exc:
                print(f"[WARN] Ground truth illisible ({gt_path}): {exc}")
                continue

            frames = data.get("frames", data) if isinstance(data, dict) else data
            if isinstance(frames, dict):
                frame_count = len(frames)
                nonempty = sum(1 for value in frames.values() if value)
                box_count = sum(len(value) for value in frames.values() if isinstance(value, list))
            elif isinstance(frames, list):
                frame_count = len(frames)
                nonempty = sum(1 for value in frames if value)
                box_count = sum(len(value) for value in frames if isinstance(value, list))
            else:
                print(f"[WARN] Format ground truth non reconnu: {gt_path}")
                continue

            print(
                f"[OK] Ground truth trouve: {gt_path} "
                f"({frame_count} frames, {nonempty} avec objets, {box_count} boites)"
            )
            return data

        print("[WARN] Aucun ground truth trouve - metriques de precision limitees")
        return None

    def _create_detector(self, model_name: str):
        """Cree le detecteur approprie."""
        if model_name == "motion":
            return MotionDetector(min_area=300)

        elif model_name == "yolo":
            return YOLOv8LightDetector(model_path="yolov8n.pt", confidence=0.25, device="cpu")

        elif model_name == "hybrid":
            return HybridDetector(
                min_area=300,
                yolo_confidence=0.25,
                yolo_check_interval=30,  # Modifie de 3 a 30 pour performance
                track_timeout=10,
            )

        else:
            raise ValueError(f"Modele inconnu: {model_name}")

    @staticmethod
    def _normalize_gt_frame(frame) -> list:
        """Retourne la liste de detections d'une frame ground truth."""
        if frame is None:
            return []
        if isinstance(frame, dict):
            detections = frame.get("detections", frame.get("objects", []))
            return detections if isinstance(detections, list) else []
        if isinstance(frame, list):
            return frame
        return []

    def _extract_ground_truth_for_frame(self, frame_index: int):
        """Extrait le ground truth d'une frame, ou None si la frame n'est pas annotee.

        None signifie "aucune annotation disponible" (frame hors couverture),
        tandis qu'une liste vide signifie "frame annotee sans objet".
        """
        if not self.ground_truth:
            return None

        frames = self.ground_truth.get("frames")
        if frames is None:
            # Ancien format: index de frame directement a la racine
            frames = self.ground_truth

        if isinstance(frames, dict):
            for key in (f"frame_{frame_index:06d}", f"frame_{frame_index}", str(frame_index)):
                if key in frames:
                    return self._normalize_gt_frame(frames[key])
            return None

        if isinstance(frames, list):
            if 0 <= frame_index < len(frames):
                return self._normalize_gt_frame(frames[frame_index])
            return None

        return None

    @staticmethod
    def _gt_box(gt_detection):
        """Retourne (x, y, w, h) en coordonnees coin superieur gauche."""
        if isinstance(gt_detection, dict):
            raw = gt_detection.get("bbox")
            if raw is None and all(k in gt_detection for k in ("x", "y", "w", "h")):
                raw = [gt_detection[k] for k in ("x", "y", "w", "h")]
        else:
            raw = gt_detection

        if not isinstance(raw, (list, tuple)) or len(raw) != 4:
            return None
        try:
            x, y, w, h = (float(value) for value in raw)
        except (TypeError, ValueError):
            return None
        if w <= 0 or h <= 0:
            return None
        return x, y, w, h

    @staticmethod
    def _detection_box(detection: Detection):
        """Convertit une Detection (centre x/y) en (x, y, w, h) coin superieur gauche."""
        try:
            x = float(detection.x)
            y = float(detection.y)
            w = float(detection.width)
            h = float(detection.height)
        except (AttributeError, TypeError, ValueError):
            return None
        if w <= 0 or h <= 0:
            return None
        return x - w / 2.0, y - h / 2.0, w, h

    def _calculate_iou(self, detection: Detection, gt_detection):
        """Calcule l'IoU entre une Detection (centre) et une boite ground truth."""
        det_box = self._detection_box(detection)
        gt_box = self._gt_box(gt_detection)
        if det_box is None or gt_box is None:
            return 0.0

        x1 = max(det_box[0], gt_box[0])
        y1 = max(det_box[1], gt_box[1])
        x2 = min(det_box[0] + det_box[2], gt_box[0] + gt_box[2])
        y2 = min(det_box[1] + det_box[3], gt_box[1] + gt_box[3])

        if x2 <= x1 or y2 <= y1:
            return 0.0

        intersection = (x2 - x1) * (y2 - y1)
        det_area = det_box[2] * det_box[3]
        gt_area = gt_box[2] * gt_box[3]
        union = det_area + gt_area - intersection

        return intersection / union if union > 0 else 0.0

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
            video_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            target_frames = int(self.config.duration_seconds * fps_source)
            if target_frames <= 0:
                target_frames = int(self.config.duration_seconds * 30)  # Defaut 30 FPS
            if video_frames > 0:
                target_frames = min(target_frames, video_frames)

            print("[Config] Configuration:")
            print(f"   Video: {Path(self.config.video_path).name}")
            print(f"   Duree: {self.config.duration_seconds}s")
            print(f"   Frames: {target_frames} (video: {video_frames or 'inconnu'})")
            print(f"   FPS source: {fps_source:.1f}")

            # Initialiser suivi
            total_frames = 0
            total_latency = 0.0
            latencies = []
            detection_counts = []
            true_positives = 0
            false_positives = 0
            false_negatives = 0
            gt_frames_evaluated = 0
            gt_detections_total = 0
            cpu_samples = []
            memory_samples = []
            process = psutil.Process(os.getpid()) if psutil is not None else None
            if process is not None:
                process.cpu_percent(interval=None)  # Prime the non-blocking sampler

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

                if process is not None:
                    cpu_samples.append(process.cpu_percent(interval=None))
                    memory_samples.append(process.memory_info().rss / (1024 * 1024))

                # Comparer avec ground truth si disponible
                gt_detections = self._extract_ground_truth_for_frame(frame_idx)
                if gt_detections is not None:
                    gt_frames_evaluated += 1
                    gt_detections_total += len(gt_detections)

                    # Matching par frame: une GT ne peut etre associee qu'une fois.
                    matched_gt = set()
                    frame_tp = 0
                    for det in sorted(detections, key=lambda item: item.confidence, reverse=True):
                        best_iou = 0.0
                        best_gt_idx = -1

                        for gt_idx, gt_det in enumerate(gt_detections):
                            if gt_idx in matched_gt:
                                continue

                            iou = self._calculate_iou(det, gt_det)
                            if iou >= self.config.iou_threshold and iou > best_iou:
                                best_iou = iou
                                best_gt_idx = gt_idx

                        if best_gt_idx != -1:
                            frame_tp += 1
                            matched_gt.add(best_gt_idx)

                    true_positives += frame_tp
                    false_positives += len(detections) - frame_tp
                    false_negatives += len(gt_detections) - len(matched_gt)

                # Afficher progres
                if frame_idx % 30 == 0:
                    current_fps = (
                        (frame_idx + 1) / (time.time() - start_time)
                        if (time.time() - start_time) > 0
                        else 0
                    )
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
            metrics.detections_per_frame = (
                metrics.detection_count / total_frames if total_frames > 0 else 0
            )

            # Calcul jitter (variation de latence)
            if len(latencies) > 1:
                avg_latency = metrics.avg_latency_ms
                variance = sum((lat - avg_latency) ** 2 for lat in latencies) / len(latencies)
                metrics.jitter_ms = variance**0.5  # Ecart-type

            # Metriques de precision
            metrics.gt_frames_evaluated = gt_frames_evaluated
            metrics.gt_detections = gt_detections_total
            metrics.true_positives = true_positives
            metrics.false_positives = false_positives
            metrics.false_negatives = false_negatives
            metrics.iou_threshold = self.config.iou_threshold
            if gt_frames_evaluated > 0:
                if true_positives + false_positives > 0:
                    metrics.precision = true_positives / (true_positives + false_positives)
                if true_positives + false_negatives > 0:
                    metrics.recall = true_positives / (true_positives + false_negatives)
                if metrics.precision + metrics.recall > 0:
                    metrics.f1_score = (
                        2
                        * (metrics.precision * metrics.recall)
                        / (metrics.precision + metrics.recall)
                    )

            # Stabilite des detections
            if len(detection_counts) > 1:
                avg_detections = metrics.detections_per_frame
                if avg_detections > 0:
                    variance = sum(
                        (count - avg_detections) ** 2 for count in detection_counts
                    ) / len(detection_counts)
                    metrics.detection_stability = variance**0.5 / avg_detections  # CV normalise

            metrics.target_fps_achieved = metrics.avg_fps >= self.config.target_fps

            if cpu_samples:
                metrics.avg_cpu_percent = sum(cpu_samples) / len(cpu_samples)
            if memory_samples:
                metrics.avg_memory_mb = sum(memory_samples) / len(memory_samples)

            # Affichage resultats
            print(f"\n[Resultats] RESULTATS {model_name.upper()}:")
            print(f"   FPS moyen: {metrics.avg_fps:.1f} ({metrics.target_fps} cible)")
            print(f"   Latence: {metrics.avg_latency_ms:.1f}ms (jitter: {metrics.jitter_ms:.1f}ms)")
            print(f"   Detections/frame: {metrics.detections_per_frame:.2f}")
            if gt_frames_evaluated > 0:
                print(
                    f"   GT: {gt_frames_evaluated} frames, {gt_detections_total} boites "
                    f"| TP: {true_positives}, FP: {false_positives}, FN: {false_negatives}"
                )
                print(
                    f"   Precision: {metrics.precision:.3f}, Rappel: {metrics.recall:.3f}, F1: {metrics.f1_score:.3f}"
                )
            else:
                print("   Precision: non evaluee (aucune frame ground truth)")
            print(f"   Stabilite detection: {metrics.detection_stability:.3f}")
            print(f"   CPU: {metrics.avg_cpu_percent:.1f}% | RSS: {metrics.avg_memory_mb:.1f} MB")

            return metrics

        except Exception as e:  # noqa: BLE001 - report the failure and keep other models running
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
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            # En-tete
            writer.writerow(
                [
                    "model",
                    "avg_fps",
                    "target_fps",
                    "target_fps_achieved",
                    "avg_latency_ms",
                    "jitter_ms",
                    "processed_frames",
                    "total_frames",
                    "detection_count",
                    "detections_per_frame",
                    "precision",
                    "recall",
                    "f1_score",
                    "detection_stability",
                    "gt_frames_evaluated",
                    "gt_detections",
                    "true_positives",
                    "false_positives",
                    "false_negatives",
                    "iou_threshold",
                    "avg_cpu_percent",
                    "avg_memory_mb",
                ]
            )

            # Donnees
            for model_name, metrics in all_metrics.items():
                writer.writerow(
                    [
                        model_name,
                        metrics.avg_fps,
                        metrics.target_fps,
                        metrics.target_fps_achieved,
                        metrics.avg_latency_ms,
                        metrics.jitter_ms,
                        metrics.processed_frames,
                        metrics.total_frames,
                        metrics.detection_count,
                        metrics.detections_per_frame,
                        metrics.precision,
                        metrics.recall,
                        metrics.f1_score,
                        metrics.detection_stability,
                        metrics.gt_frames_evaluated,
                        metrics.gt_detections,
                        metrics.true_positives,
                        metrics.false_positives,
                        metrics.false_negatives,
                        metrics.iou_threshold,
                        metrics.avg_cpu_percent,
                        metrics.avg_memory_mb,
                    ]
                )

        # JSON complet
        json_path = Path(self.config.output_dir) / f"benchmark_fast_{timestamp}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "config": asdict(self.config),
                    "metrics": {k: asdict(v) for k, v in all_metrics.items()},
                },
                f,
                indent=2,
            )

        # Rapport Markdown
        md_path = Path(self.config.output_dir) / f"benchmark_fast_{timestamp}.md"
        self._generate_report(all_metrics, md_path)

        print("\n[Info] Resultats sauvegardes:")
        print(f"   CSV: {csv_path}")
        print(f"   JSON: {json_path}")
        print(f"   Rapport: {md_path}")

    def _generate_report(self, all_metrics: dict[str, FastBenchmarkMetrics], output_path: Path):
        """Genere un rapport Markdown lisible."""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("# RAPPORT BENCHMARK FAST - Sentinel\n\n")

            f.write(f"**Video:** {Path(self.config.video_path).name}\n")
            f.write(f"**Duree:** {self.config.duration_seconds}s\n\n")

            f.write("## RESUME DES PERFORMANCES\n\n")
            f.write("| Modele | FPS | Latence | Precision | Rappel | F1 |\n")
            f.write("|--------|-----|---------|-----------|--------|----|\n")

            f.writelines(
                f"| {model_name} | {metrics.avg_fps:.1f} | {metrics.avg_latency_ms:.1f}ms | "
                f"{metrics.precision:.3f} | {metrics.recall:.3f} | {metrics.f1_score:.3f} |\n"
                for model_name, metrics in all_metrics.items()
            )

            f.write("\n## DETAILS PAR MODELE\n\n")

            for model_name, metrics in all_metrics.items():
                f.write(f"### {model_name.upper()}\n\n")
                f.write(f"- **FPS moyen:** {metrics.avg_fps:.1f} (cible: {metrics.target_fps})\n")
                f.write(
                    f"- **Latence:** {metrics.avg_latency_ms:.1f}ms +/- {metrics.jitter_ms:.1f}ms\n"
                )
                f.write(
                    f"- **Trames traitees:** {metrics.processed_frames}/{metrics.total_frames}\n"
                )
                f.write(f"- **Detections/frame:** {metrics.detections_per_frame:.2f}\n")
                f.write(f"- **Stabilite:** {metrics.detection_stability:.3f}\n")
                f.write(
                    f"- **CPU:** {metrics.avg_cpu_percent:.1f}% | **RSS:** {metrics.avg_memory_mb:.1f} MB\n"
                )

                if metrics.gt_frames_evaluated > 0:
                    f.write(f"- **Metriques precision (IoU >= {metrics.iou_threshold:.2f}):**\n")
                    f.write(
                        f"  - Precision: {metrics.precision:.3f}, Rappel: {metrics.recall:.3f}, F1: {metrics.f1_score:.3f}\n"
                    )
                    f.write(
                        f"  - Frames GT evaluees: {metrics.gt_frames_evaluated}, boites GT: {metrics.gt_detections}\n"
                    )
                    f.write(
                        f"  - TP: {metrics.true_positives}, FP: {metrics.false_positives}, FN: {metrics.false_negatives}\n\n"
                    )

            f.write("## RECOMMANDATIONS\n\n")

            # Meilleur FPS
            best_fps_model = max(all_metrics.items(), key=lambda x: x[1].avg_fps)[0]
            f.write(f"- **Performance:** {best_fps_model.upper()} a le meilleur debit\n")

            # Meilleure latence
            best_latency_model = min(all_metrics.items(), key=lambda x: x[1].avg_latency_ms)[0]
            f.write(f"- **Reactivite:** {best_latency_model.upper()} a la meilleure latence\n")

            # Meilleur F1 (si ground truth disponible)
            if self.ground_truth:
                evaluated = {k: v for k, v in all_metrics.items() if v.gt_frames_evaluated > 0}
                if evaluated:
                    best_f1_model = max(evaluated.items(), key=lambda x: x[1].f1_score)[0]
                    f.write(
                        f"- **Precision globale:** {best_f1_model.upper()} a le meilleur F1-score\n"
                    )

            f.write("\n## CONFIGURATION\n\n")
            f.write(f"- **Detecteurs testes:** {', '.join(all_metrics.keys())}\n")
            f.write(f"- **FPS cible:** {self.config.target_fps}\n")
            f.write(f"- **Seuil IoU:** {self.config.iou_threshold:.2f}\n")
            f.write(f"- **Ground truth:** {'oui' if self.ground_truth else 'non'}\n")
            f.write("- **Dispositif:** CPU (par defaut)\n")


def main(argv=None):
    from sentinel.console import configure_stdio

    configure_stdio()
    parser = argparse.ArgumentParser(description="Benchmark rapide des detecteurs Sentinel")
    parser.add_argument("--video", required=True, help="Chemin vers video MP4")
    parser.add_argument("--duration", type=int, default=60, help="Duree benchmark en secondes")
    parser.add_argument("--models", default="motion,yolo,hybrid", help="Modeles a evaluer")
    parser.add_argument("--output-dir", default="./benchmark_results", help="Dossier de sortie")
    parser.add_argument("--target-fps", type=int, default=15, help="FPS cible pour streaming")
    parser.add_argument(
        "--gt", default=None, help="Chemin explicite vers un fichier ground truth Ostrich v2"
    )
    parser.add_argument(
        "--iou-threshold", type=float, default=0.5, help="Seuil IoU pour compter un true positive"
    )

    args = parser.parse_args(argv)

    # Verifier fichier video
    if not os.path.isfile(args.video):
        print(f"[ERROR] Fichier video non trouve: {args.video}")
        print("   Utilise une video MP4 reelle, par exemple: videos\\BDCdroneE1.mp4")
        sys.exit(1)

    # Creer configuration
    config = BenchmarkConfig(
        video_path=args.video,
        duration_seconds=args.duration,
        models=args.models.split(","),
        output_dir=args.output_dir,
        target_fps=args.target_fps,
        ground_truth_path=args.gt,
        iou_threshold=args.iou_threshold,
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
            print("\n" + "[SUMMARY]" * 5)
            print("BENCHMARK FAST TERMINE!")
            print("[SUMMARY]" * 5)

            for model_name, metrics in results.items():
                status = "[OK]" if metrics.avg_fps >= config.target_fps else "[WARN]"
                print(
                    f"{status} {model_name:8s} | FPS: {metrics.avg_fps:5.1f} | Latence: {metrics.avg_latency_ms:6.1f}ms | F1: {metrics.f1_score:.3f}"
                )

        else:
            print("[ERROR] Aucune metrique generee")
            sys.exit(1)

    except Exception as e:  # noqa: BLE001 - top-level CLI error reporting
        print(f"[ERROR] Erreur benchmark: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
