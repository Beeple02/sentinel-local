"""Teste YOLOv8n en ONNX vs PyTorch pour voir si ONNX est plus rapide."""

import time
import numpy as np
import subprocess
import sys

def test_onnx_vs_pytorch():
    """Compare ONNX Runtime vs PyTorch performance."""
    print("=" * 60)
    print("  COMPARAISON ONNX vs PyTorch POUR YOLOv8")
    print("=" * 60)
    
    # Créer image de test
    test_image = np.random.randint(0, 255, (360, 640, 3), dtype=np.uint8)
    
    print("\n1. Vérification des installations:")
    print("-" * 40)
    
    # Tester PyTorch
    try:
        import torch
        print(f"[OK] PyTorch version: {torch.__version__}")
        print(f"   CUDA disponible: {torch.cuda.is_available()}")
    except ImportError:
        print("[ERROR] PyTorch non installé")
        return
    
    # Tester ONNX Runtime
    try:
        import onnxruntime
        print(f"[OK] ONNX Runtime version: {onnxruntime.__version__}")
        print(f"   Providers: {onnxruntime.get_available_providers()}")
    except ImportError:
        print("[ERROR] ONNX Runtime non installé")
        print("   Installez: pip install onnxruntime onnxruntime-gpu")
        return
    
    print("\n2. Besoin de télécharger YOLOv8n en ONNX...")
    print("-" * 40)
    
    # Vérifier si onnx modèle existe
    import os
    if not os.path.exists("yolov8n.onnx"):
        print("Téléchargement de YOLOv8n.onnx...")
        try:
            # Essayer de télécharger
            import urllib.request
            url = "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.onnx"
            urllib.request.urlretrieve(url, "yolov8n.onnx")
            print("[OK] Téléchargé: yolov8n.onnx")
        except Exception as e:
            print(f"[ERROR] Échec téléchargement: {e}")
            print("Exportez depuis PyTorch: yolo export model=yolov8n.pt format=onnx")
            return
    else:
        print("[OK] Modèle ONNX déjà présent: yolov8n.onnx")
    
    print("\n3. Test simple de latence ONNX:")
    print("-" * 40)
    
    try:
        import cv2
        import onnxruntime as ort
        
        # Charger modèle ONNX
        print("Chargement modèle ONNX...")
        start_load = time.perf_counter()
        session = ort.InferenceSession("yolov8n.onnx", providers=["CPUExecutionProvider"])
        load_time = (time.perf_counter() - start_load) * 1000
        print(f"   Temps chargement ONNX: {load_time:.1f} ms")
        
        # Préparer image pour ONNX
        # YOLOv8 onnx attend [1, 3, 640, 640] normalisé
        image_rgb = cv2.cvtColor(test_image, cv2.COLOR_BGR2RGB)
        image_resized = cv2.resize(image_rgb, (640, 640))
        image_normalized = image_resized.astype(np.float32) / 255.0
        image_transposed = np.transpose(image_normalized, (2, 0, 1))  # HWC to CHW
        image_batch = np.expand_dims(image_transposed, axis=0)  # Add batch dimension
        
        # Test inférence
        print("Test inférence ONNX (3 runs)...")
        latencies = []
        for i in range(3):
            start_inf = time.perf_counter()
            
            # Exécuter inférence
            inputs = {session.get_inputs()[0].name: image_batch}
            outputs = session.run(None, inputs)
            
            inference_time = (time.perf_counter() - start_inf) * 1000
            latencies.append(inference_time)
            print(f"   Run {i+1}: {inference_time:.1f} ms")
        
        avg_onnx = sum(latencies) / len(latencies)
        print(f"   Moyenne ONNX: {avg_onnx:.1f} ms")
        
    except Exception as e:
        print(f"[ERROR] Erreur ONNX: {e}")
        avg_onnx = None
    
    print("\n4. Comparaison avec PyTorch (~350ms):")
    print("-" * 40)
    
    if avg_onnx:
        print(f"   PyTorch ultralytics: ~350 ms (vos tests)")
        print(f"   ONNX Runtime: {avg_onnx:.1f} ms")
        
        speedup = 350 / avg_onnx if avg_onnx > 0 else 0
        print(f"   Speedup potentiel: {speedup:.1f}×")
        
        if speedup > 1.5:
            print("   [OK] ONNX est significativement plus rapide!")
            print("   Recommandation: Utiliser ONNX pour le détecteur hybride")
        elif speedup > 1.1:
            print("   [WARN]  ONNX est légèrement plus rapide")
        else:
            print("   [ERROR] Pas de gain significatif avec ONNX")
    else:
        print("   Impossible de comparer (ONNX test échoué)")
    
    print("\n5. Options pour améliorer les performances:")
    print("-" * 40)
    print("A. ONNX Runtime (testé ci-dessus)")
    print("B. OpenVINO (Intel) - 2-3× plus rapide que ONNX sur CPU")
    print("C. TensorRT (NVIDIA) - 5-10× sur GPU")
    print("D. Google Coral TPU - 30 FPS pour ~$60")
    print("E. NVIDIA Jetson Nano - 15-20 FPS avec TensorRT")
    
    print("\n" + "=" * 60)
    print("  RECOMMANDATIONS")
    print("=" * 60)
    
    if avg_onnx and avg_onnx < 200:
        print("1. Migrer vers ONNX pour 2× speedup")
        print("2. Tester avec yolo_check_interval = 15-20")
        print("3. Objectif: 15-20 FPS atteignable")
    else:
        print("1. [ERROR] Votre hardware est trop lent pour YOLO en temps réel")
        print("2. [ALERT] Considérez hardware dédié (Coral TPU, Jetson)")
        print("3. [FAST] Alternative: Motion-only + YOLO en thread séparé")
        print("4. [METRICS] Pour drone: 25 FPS motion-only acceptable pour MVP")
    
    return avg_onnx

def main():
    """Fonction principale."""
    print("Ce script compare ONNX vs PyTorch pour YOLOv8.")
    print("ONNX peut être 2-3× plus rapide sur CPU.")
    print()
    
    onnx_speed = test_onnx_vs_pytorch()
    
    print("\nProchaines étapes:")
    print("1. Si ONNX < 200ms: migrer le détecteur hybride vers ONNX")
    print("2. Si ONNX > 200ms: considérer motion-only pour drone")
    print("3. Toujours: benchmark avec motion-only pour référence")
    print()
    print("Commande de référence motion-only:")
    print("   .venv\\Scripts\\python.exe scripts\\benchmark_fps.py --config configs\\fast_motion.toml --frames 50")

if __name__ == "__main__":
    main()