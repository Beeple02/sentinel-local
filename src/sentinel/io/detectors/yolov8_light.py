"""YOLOv8 detector optimisé pour la détection de personnes uniquement et haute performance."""

import time
from typing import List, Optional
import cv2
import numpy as np

from sentinel.core.world import Detection


class YOLOv8LightDetector:
    """Détecteur YOLOv8 optimisé pour la détection de personnes uniquement.
    
    Features:
    - Utilise ultralytics pour l'inférence (plus rapide que ONNX Runtime pour YOLOv8)
    - Supporte uniquement la classe "person" (classe 0)
    - Résolution d'entrée réglable (160, 320, 640)
    - Cache le modèle pour éviter de recharger
    - NMS optimisé
    """
    
    def __init__(self, 
                 model_path: str = "yolov8n.pt",
                 confidence: float = 0.35,
                 nms_threshold: float = 0.45,
                 input_size: int = 320,
                 device: str = "cpu"):
        """
        Args:
            model_path: Chemin vers le modèle YOLOv8 (.pt) ou nom du modèle
            confidence: Seuil de confiance minimal
            nms_threshold: Seuil NMS
            input_size: Taille d'entrée du modèle (carré)
            device: Device PyTorch ('cpu' ou 'cuda')
        """
        self.confidence = confidence
        self.nms_threshold = nms_threshold
        self.input_size = input_size
        self.device = device
        self.latency_ms = 0
        
        # On importe ultralytics seulement ici pour éviter la dépendance obligatoire
        try:
            from ultralytics import YOLO
        except ImportError as e:
            raise ImportError(
                "ultralytics non installé. Installez-le avec: pip install ultralytics"
            ) from e
        
        # Charger le modèle avec optimisation
        self.model = YOLO(model_path)
        self.model.to(device)
        
        # Ne PAS fusionner pour le CPU (peut ralentir)
        if device == 'cuda':
            self.model.fuse()  # Fusion pour GPU seulement
        
        # Configurer pour l'inférence rapide
        self.model.overrides = {
            'conf': confidence,
            'iou': nms_threshold,
            'imgsz': input_size,
            'max_det': 50,  # Maximum de détections réduit
            'device': device,
            'verbose': False,
            'half': False,   # Pas de demi-précision sur CPU
        }
        
        print(f"YOLOv8LightDetector chargé: {model_path}, size={input_size}, device={device}")
    
    def detect(self, frame: np.ndarray) -> List[Detection]:
        """Détecter les personnes dans une frame."""
        t_start = time.perf_counter()
        
        # Inférence
        results = self.model(frame, **self.model.overrides)[0]
        
        detections = []
        h, w = frame.shape[:2]
        
        if results.boxes is not None:
            boxes = results.boxes.xywh.cpu().numpy()  # x_center, y_center, width, height
            confs = results.boxes.conf.cpu().numpy()
            cls_ids = results.boxes.cls.cpu().numpy()
            
            for box, conf, cls_id in zip(boxes, confs, cls_ids):
                # Filtrer uniquement les personnes (classe 0)
                if int(cls_id) == 0 and conf >= self.confidence:
                    x_center, y_center, bw, bh = box
                    
                    # Convertir en coordonnées de boîte
                    x0 = max(0, int(x_center - bw / 2))
                    y0 = max(0, int(y_center - bh / 2))
                    x1 = min(w, int(x_center + bw / 2))
                    y1 = min(h, int(y_center + bh / 2))
                    
                    # S'assurer que la boîte a des dimensions positives
                    bw = max(1, x1 - x0)
                    bh = max(1, y1 - y0)
                    
                    detections.append(
                        Detection(
                            x=x_center,
                            y=y_center,
                            width=bw,
                            height=bh,
                            confidence=float(conf),
                            label="person"
                        )
                    )
        
        self.latency_ms = (time.perf_counter() - t_start) * 1000
        return detections


class YOLOv8TinyDetector(YOLOv8LightDetector):
    """Version encore plus légère avec YOLOv8-tiny."""
    
    def __init__(self, **kwargs):
        if 'model_path' not in kwargs:
            kwargs['model_path'] = 'yolov8n.pt'  # Modèle nano par défaut
        super().__init__(**kwargs)
        
        # Réduire encore plus les paramètres pour la vitesse
        self.model.overrides['imgsz'] = min(kwargs.get('input_size', 320), 320)
        self.model.overrides['conf'] = kwargs.get('confidence', 0.4)
        self.model.overrides['iou'] = kwargs.get('nms_threshold', 0.5)


def create_light_detector(config: dict):
    """Factory pour créer un détecteur léger à partir de la configuration."""
    model_path = config.get("model_path", "yolov8n.pt")
    confidence = config.get("yolo_confidence", 0.35)
    nms_threshold = config.get("yolo_nms_threshold", 0.45)
    input_size = config.get("yolo_input_size", 320)
    device = config.get("yolo_device", "cpu")
    
    # Détecter si CUDA est disponible
    try:
        import torch
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        device = "cpu"
    
    print(f"Création du détecteur léger: model={model_path}, size={input_size}, device={device}")
    
    return YOLOv8LightDetector(
        model_path=model_path,
        confidence=confidence,
        nms_threshold=nms_threshold,
        input_size=input_size,
        device=device
    )