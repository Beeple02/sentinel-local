"""Debug le détecteur hybride pour comprendre les performances."""

import time
from sentinel.io.detectors.hybrid import HybridDetector
import numpy as np

def debug_hybrid_performance():
    """Teste le détecteur hybride avec logging détaillé."""
    print("=" * 60)
    print("  DEBUG DÉTECTEUR HYBRIDE")
    print("=" * 60)
    
    # Créer détecteur avec config test
    detector = HybridDetector(
        min_area=300,
        yolo_confidence=0.4,
        yolo_check_interval=89,  # Config actuelle
        track_timeout=100
    )
    
    # Créer image test
    test_image = np.random.randint(0, 255, (360, 640, 3), dtype=np.uint8)
    
    print("\n1. Initialisation:")
    print(f"   yolo_check_interval: {detector.yolo_check_interval}")
    print(f"   track_timeout: {detector.track_timeout}")
    
    print("\n2. Test sur 30 frames (avec logs):")
    print("-" * 40)
    
    frame_times = []
    yolo_counts = []
    motion_counts = []
    
    for i in range(30):
        start_time = time.perf_counter()
        
        # Simuler motion parfois
        if i % 10 == 0:
            # Ajouter un peu de "motion" artificiel
            test_image[100:150, 100:250] = np.random.randint(0, 255, (50, 150, 3))
        
        # Détection
        detections = detector.detect(test_image)
        
        frame_time = (time.perf_counter() - start_time) * 1000
        frame_times.append(frame_time)
        
        # Compter combien de détections
        person_detections = [d for d in detections if d.label == "person"]
        motion_detections = [d for d in detections if d.label == "motion"]
        
        yolo_counts.append(len(person_detections))
        motion_counts.append(len(motion_detections))
        
        print(f"Frame {i+1:2d}: {frame_time:6.1f} ms, Person: {len(person_detections)}, Motion: {len(motion_detections)}, Tracks: {len(detector.tracks)}")
    
    print("\n3. Statistiques:")
    print("-" * 40)
    print(f"Temps moyen par frame: {sum(frame_times)/len(frame_times):.1f} ms")
    print(f"FPS possible: {1000/(sum(frame_times)/len(frame_times)):.1f}")
    print(f"Frames avec YOLO execution: {sum(yolo_counts)}")
    print(f"Frames avec motion detection: {sum(motion_counts)}")
    print(f"Tracks actifs max: {len(detector.tracks)}")
    
    print("\n4. Analyse:")
    print("-" * 40)
    avg_time = sum(frame_times)/len(frame_times)
    if avg_time < 50:
        print("[OK] EXCELLENT: < 50 ms -> > 20 FPS possible")
    elif avg_time < 100:
        print("[WARN]  MOYEN: < 100 ms -> ~10 FPS")
    else:
        print("[ERROR] LENT: > 100 ms -> < 10 FPS")
        if avg_time > 200:
            print("   Problème: YOLO trop lent (~350ms)")
            print("   Solution: Augmenter yolo_check_interval ou changer d'approche")
    
    print("\n5. Recommandations:")
    print("-" * 40)
    
    # Estimer combien de fois YOLO a tourné
    yolo_executions = sum(1 for i in range(30) if (i+1) % detector.yolo_check_interval == 0)
    print(f"Frames testées: 30")
    print(f"yolo_check_interval: {detector.yolo_check_interval}")
    print(f"YOLO devrait s'exécuter: {yolo_executions} fois")
    print(f"Motion detection devrait s'exécuter: 30 fois")
    
    if avg_time > 200:
        # Calculer interval optimal basé sur latence YOLO réelle
        # Hypotèse: YOLO ~350ms, motion ~10ms
        target_fps = 15  # Objectif
        frame_time_target = 1000 / target_fps  # 66.7ms
        
        # Équation: avg_time = motion_time + (yolo_time / interval)
        motion_time = 10  # ms
        yolo_time = 350  # ms (votre minimum)
        
        # interval = yolo_time / (frame_time_target - motion_time)
        optimal_interval = yolo_time / (frame_time_target - motion_time)
        optimal_interval = max(1, int(optimal_interval))
        
        print(f"\nPour atteindre {target_fps} FPS:")
        print(f"   Temps cible par frame: {frame_time_target:.1f} ms")
        print(f"   Temps motion: {motion_time} ms")
        print(f"   Temps YOLO: {yolo_time} ms")
        print(f"   Interval optimal: yolo_check_interval = {optimal_interval}")
        print(f"   -> 1 YOLO tous les {optimal_interval} frames")
        
def main():
    """Fonction principale."""
    print("Ce script debug les performances du détecteur hybride.")
    print("Il révèle pourquoi les FPS sont bas et comment les améliorer.")
    print()
    
    debug_hybrid_performance()
    
    print("\n" + "=" * 60)
    print("  CONCLUSION")
    print("=" * 60)
    print("""
Si les FPS sont < 15:
1. Vérifiez que yolo_check_interval est assez grand (> 50)
2. Testez avec motion-only pour référence: .venv\Scripts\python.exe scripts\benchmark_fps.py --config configs\fast_motion.toml --frames 50
3. Considérez l'approche alternative: motion detection + YOLO en thread séparé
4. Pensez hardware: Google Coral TPU pour YOLO à 30 FPS
    """)

if __name__ == "__main__":
    main()