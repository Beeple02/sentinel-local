"""Teste la vitesse réelle de YOLOv8 sur votre hardware."""

import time
import cv2
import numpy as np

def test_yolo_speed():
    """Mesure la latence de YOLOv8n."""
    print("=" * 50)
    print("  TEST DE VITESSE YOLOv8n")
    print("=" * 50)
    print()
    
    try:
        from sentinel.io.detectors.yolov8_light import YOLOv8LightDetector
        
        # Créer une image de test
        test_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        print("1. Chargement du modèle YOLOv8n...")
        start_load = time.perf_counter()
        detector = YOLOv8LightDetector(
            model_path="yolov8n.pt",
            confidence=0.4,
            input_size=320,
            device="cpu"
        )
        load_time = (time.perf_counter() - start_load) * 1000
        print(f"   Temps de chargement: {load_time:.1f} ms")
        
        print()
        print("2. Test d'inférence (10 runs pour moyenne):")
        
        latencies = []
        for i in range(10):
            start_inf = time.perf_counter()
            detections = detector.detect(test_image)
            inference_time = (time.perf_counter() - start_inf) * 1000
            latencies.append(inference_time)
            
            if i < 3:  # Afficher juste les 3 premiers
                print(f"   Run {i+1}: {inference_time:.1f} ms, {len(detections)} détections")
        
        avg_latency = sum(latencies) / len(latencies)
        min_latency = min(latencies)
        max_latency = max(latencies)
        
        print(f"   Moyenne (10 runs): {avg_latency:.1f} ms")
        print(f"   Minimum: {min_latency:.1f} ms")
        print(f"   Maximum: {max_latency:.1f} ms")
        
        print()
        print("3. Analyse des performances:")
        print("=" * 50)
        
        if avg_latency < 30:
            fps_possible = 1000 / avg_latency
            print(f"   [OK] EXCELLENT: {avg_latency:.1f} ms -> {fps_possible:.1f} FPS possible")
            print(f"   Configuration recommandée: yolo_check_interval = 3")
            
        elif avg_latency < 100:
            fps_possible = 1000 / avg_latency
            print(f"   [OK] BON: {avg_latency:.1f} ms -> {fps_possible:.1f} FPS possible")
            print(f"   Configuration recommandée: yolo_check_interval = 5")
            
        elif avg_latency < 200:
            fps_possible = 1000 / avg_latency
            print(f"   [WARN]  MOYEN: {avg_latency:.1f} ms -> {fps_possible:.1f} FPS possible")
            print(f"   Configuration recommandée: yolo_check_interval = 15")
            
        else:
            fps_possible = 1000 / avg_latency
            print(f"   [ERROR] LENT: {avg_latency:.1f} ms -> {fps_possible:.1f} FPS possible")
            print(f"   Configuration recommandée: yolo_check_interval = 30")
            print(f"   CONSIDERATION: Utiliser motion-only pour FPS > 20")
        
        print()
        print("4. Recommandations pour détecteur hybride:")
        print("   - Motion detection: ~10 ms (100 FPS)")
        print(f"   - YOLO verification: ~{avg_latency:.1f} ms ({fps_possible:.1f} FPS)")
        print(f"   - Ratio optimal: 1 YOLO frame pour {int(avg_latency / 10)} motion frames")
        
        # Suggérer configuration
        suggested_interval = max(3, int(avg_latency / 15))
        print()
        print(f"5. Configuration suggérée pour hybrid_person.toml:")
        print(f"   yolo_check_interval = {suggested_interval}")
        print(f"   # 1 YOLO check tous les {suggested_interval} frames")
        print(f"   # FPS attendu: ~{1000/(10 + avg_latency/suggested_interval):.1f}")
        
        return avg_latency, suggested_interval
        
    except Exception as e:
        print(f"[ERROR] Erreur: {e}")
        return None, None

def main():
    """Fonction principale."""
    print("Ce script mesure la performance réelle de YOLOv8 sur votre machine.")
    print("Les résultats déterminent la configuration optimale du détecteur hybride.")
    print()
    
    latency, interval = test_yolo_speed()
    
    if latency:
        print()
        print("=" * 50)
        print("  PROCHAINES ÉTAPES")
        print("=" * 50)
        print()
        print("1. Mettre à jour configs/hybrid_person.toml avec:")
        print(f"   yolo_check_interval = {interval}")
        print()
        print("2. Tester à nouveau:")
        print("   .venv\\Scripts\\python.exe -m sentinel.cli run --config configs\\hybrid_person.toml --source synthetic --frames 50")
        print()
        print("3. Benchmark:")
        print("   .venv\\Scripts\\python.exe scripts\\benchmark_fps.py --config configs\\hybrid_person.toml --frames 50")
        print()

if __name__ == "__main__":
    main()