"""Teste les performances du détecteur hybride en ignorant le chargement initial."""

import time
import numpy as np
from sentinel.io.detectors.hybrid import HybridDetector

def test_steady_state_performance():
    """Teste les performances après le démarrage (steady state)."""
    print("=" * 60)
    print("  TEST PERFORMANCES STEADY-STATE HYBRIDE")
    print("=" * 60)
    print()
    print("Objectif: Mesurer les performances APRÈS le chargement initial")
    print("(Ignorer les 5-10 premières frames avec chargement YOLO)")
    print()
    
    # Créer détecteur
    print("1. Création détecteur hybride (yolo_check_interval = 89)...")
    detector = HybridDetector(
        min_area=300,
        yolo_confidence=0.4,
        yolo_check_interval=89,
        track_timeout=100
    )
    
    # Créer séquence d'images test avec mouvement simulé
    print("2. Préparation séquence test (100 frames)...")
    images = []
    for i in range(100):
        img = np.random.randint(0, 255, (360, 640, 3), dtype=np.uint8)
        # Simuler mouvement toutes les 10 frames
        if i % 10 == 0:
            img[100:150, 100:250] = np.random.randint(0, 255, (50, 150, 3))
        images.append(img)
    
    print("3. Test en ignorant les 10 premières frames (chargement)...")
    print("-" * 50)
    
    frame_times = []
    results = []
    
    for i, img in enumerate(images):
        start_time = time.perf_counter()
        detections = detector.detect(img)
        frame_time = (time.perf_counter() - start_time) * 1000
        
        frame_times.append(frame_time)
        
        # Compter détections
        person = len([d for d in detections if d.label == "person"])
        motion = len([d for d in detections if d.label == "motion"])
        
        # Afficher seulement certaines frames
        if i < 15 or (i % 25 == 0 and i > 0):
            print(f"Frame {i+1:3d}: {frame_time:6.1f} ms, Person: {person}, Motion: {motion}")
        
        results.append({
            'frame': i,
            'time': frame_time,
            'person': person,
            'motion': motion,
            'has_yolo': detector.yolo_available and (i % 89 == 0)
        })
    
    print("-" * 50)
    
    # Analyser en ignorant les premières frames (chargement YOLO)
    warmup_frames = 10
    steady_state_frames = frame_times[warmup_frames:]
    
    print(f"4. Analyse steady-state (frames {warmup_frames+1}-100):")
    print(f"   Frames analysées: {len(steady_state_frames)}")
    print(f"   Temps moyen: {sum(steady_state_frames)/len(steady_state_frames):.1f} ms")
    print(f"   FPS moyen: {1000/(sum(steady_state_frames)/len(steady_state_frames)):.1f}")
    print(f"   Temps min: {min(steady_state_frames):.1f} ms")
    print(f"   Temps max: {max(steady_state_frames):.1f} ms")
    
    # Compter combien de fois YOLO a tourné
    yolo_executions = sum(1 for r in results[warmup_frames:] if r['has_yolo'])
    print(f"   YOLO executions: {yolo_executions}")
    
    # Calculer FPS théorique optimal
    avg_time = sum(steady_state_frames)/len(steady_state_frames)
    
    print()
    print("5. Distribution des temps de frame:")
    print("-" * 50)
    
    # Catégoriser
    fast_frames = [t for t in steady_state_frames if t < 50]
    medium_frames = [t for t in steady_state_frames if 50 <= t < 200]
    slow_frames = [t for t in steady_state_frames if t >= 200]
    
    print(f"   Fast (< 50ms): {len(fast_frames)} frames ({len(fast_frames)/len(steady_state_frames)*100:.1f}%)")
    print(f"   Medium (50-200ms): {len(medium_frames)} frames ({len(medium_frames)/len(steady_state_frames)*100:.1f}%)")
    print(f"   Slow (> 200ms): {len(slow_frames)} frames ({len(slow_frames)/len(steady_state_frames)*100:.1f}%)")
    
    print()
    print("6. Recommandations basées sur steady-state:")
    print("-" * 50)
    
    if avg_time < 50:
        print("[OK] EXCELLENT: < 50 ms -> > 20 FPS atteignable")
        print("   yolo_check_interval = 89 est bon")
        print("   FPS réel: 15-20 FPS probable")
        
    elif avg_time < 100:
        print("[WARN]  MOYEN: < 100 ms -> 10-15 FPS")
        print("   Considérer yolo_check_interval = 30-40")
        print("   Objectif 15 FPS: réduire yolo_check_interval")
        
    else:
        print("[ERROR] LENT: > 100 ms -> < 10 FPS")
        print("   Problème: YOLO trop lent même avec interval 89")
        print("   Solutions:")
        print("   1. Augmenter yolo_check_interval à 150+")
        print("   2. Pré-charger YOLO au démarrage")
        print("   3. Utiliser motion-only pour FPS > 20")
    
    # Calculer interval optimal basé sur votre observation
    print()
    print("7. Votre observation: 'Exceptionnellement efficace après démarrage'")
    print("-" * 50)
    print("Ceci s'explique par:")
    print("   - Chargement YOLO: 8-9 secondes (Frame 1)")
    print("   - Inférence YOLO: 350-450 ms (quand exécuté)")
    print("   - Motion detection: 10-15 ms (toutes les frames)")
    print("   - Avec yolo_check_interval=89: YOLO 1× tous les 89 frames")
    print()
    print("Performance théorique moyenne:")
    motion_time = 15  # ms
    yolo_time = 400   # ms (votre minimum)
    interval = 89
    
    avg_theoretical = motion_time + (yolo_time / interval)
    fps_theoretical = 1000 / avg_theoretical
    
    print(f"   Motion: {motion_time} ms/frame")
    print(f"   YOLO: {yolo_time} ms, exécuté 1×/{interval} frames")
    print(f"   -> Temps moyen: {avg_theoretical:.1f} ms")
    print(f"   -> FPS théorique: {fps_theoretical:.1f}")
    
    return avg_time, steady_state_frames

def main():
    """Fonction principale."""
    print("Ce teste les performances RÉELLES après le chargement initial.")
    print("Important pour comprendre pourquoi 'efficace après démarrage'.")
    print()
    
    avg_time, frames = test_steady_state_performance()
    
    print()
    print("=" * 60)
    print("  ACTIONS RECOMMANDÉES")
    print("=" * 60)
    
    # Recommander configuration
    if avg_time < 65:  # 1000/65 = ~15 FPS
        print("1. [OK] Votre configuration actuelle (interval=89) est BONNE")
        print("   - FPS steady-state: > 15 probable")
        print("   - Conserver configs/hybrid_person.toml")
    else:
        print("1. [WARN]  Ajuster configuration pour meilleur FPS")
        print("   - Éditer configs/hybrid_person.toml")
        print("   - Augmenter yolo_check_interval")
    
    print()
    print("2. Pour réduire l'impact du chargement initial:")
    print("   - Pré-charger YOLO au démarrage de l'application")
    print("   - Afficher 'Chargement...' pendant 8-9 secondes")
    print("   - Démarrer avec motion-only, activer YOLO après chargement")
    
    print()
    print("3. Commandes pour tester sur votre drone:")
    print("   # Ignorer les premières frames lentes")
    print("   .venv\\Scripts\\python.exe -m sentinel.cli run --config configs\\hybrid_person.toml --frames 200")
    print()
    print("   # Tester motion-only pour comparaison")
    print("   .\\run_fast.ps1 --frames 200")

if __name__ == "__main__":
    main()