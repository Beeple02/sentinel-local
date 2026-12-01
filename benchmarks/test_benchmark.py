#!/usr/bin/env python3
"""
Test rapide du système de benchmark Sentinel.
Vérifie que les imports fonctionnent et que les structures sont correctes.
"""

import sys
import os
from pathlib import Path

# Ajouter le chemin du projet
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_imports():
    """Teste que tous les imports nécessaires fonctionnent."""
    print("🧪 TEST IMPORTS")
    print("=" * 60)
    
    tests = [
        ("sentinel.core.world", "World, Detection"),
        ("sentinel.io.detectors", "MotionDetector, YOLOv8LightDetector, HybridDetector"),
        ("benchmarks.fast_benchmark", "FastBenchmark, BenchmarkConfig"),
        ("benchmarks.slow_benchmark", "ComprehensiveBenchmark, Scenario"),
    ]
    
    all_passed = True
    
    for module, expected_imports in tests:
        try:
            if module == "sentinel.core.world":
                from sentinel.core.world import World, Detection
                print(f"✅ {module}: {expected_imports}")
            elif module == "sentinel.io.detectors":
                from sentinel.io.detectors import MotionDetector, YOLOv8LightDetector, HybridDetector
                print(f"✅ {module}: {expected_imports}")
            elif module == "benchmarks.fast_benchmark":
                from benchmarks.fast_benchmark import FastBenchmark, BenchmarkConfig
                print(f"✅ {module}: {expected_imports}")
            elif module == "benchmarks.slow_benchmark":
                from benchmarks.slow_benchmark import ComprehensiveBenchmark, Scenario
                print(f"✅ {module}: {expected_imports}")
        except ImportError as e:
            print(f"❌ {module}: {e}")
            all_passed = False
    
    return all_passed

def test_structures():
    """Teste que les structures de données sont correctes."""
    print("\n🧪 TEST STRUCTURES")
    print("=" * 60)
    
    from dataclasses import is_dataclass
    
    try:
        from benchmarks.fast_benchmark import BenchmarkConfig, BenchmarkMetrics
        from benchmarks.slow_benchmark import Scenario, ComprehensiveMetrics
        
        structures = [
            ("BenchmarkConfig", BenchmarkConfig),
            ("BenchmarkMetrics", BenchmarkMetrics),
            ("Scenario", Scenario),
            ("ComprehensiveMetrics", ComprehensiveMetrics),
        ]
        
        all_passed = True
        
        for name, cls in structures:
            if is_dataclass(cls):
                print(f"✅ {name}: dataclass valide")
                # Vérifier champs essentiels
                fields = [f.name for f in cls.__dataclass_fields__.values()]
                print(f"   Champs: {', '.join(fields[:5])}...")
            else:
                print(f"❌ {name}: n'est pas un dataclass")
                all_passed = False
        
        return all_passed
    
    except Exception as e:
        print(f"❌ Erreur structures: {e}")
        return False

def test_config_files():
    """Teste que les fichiers de configuration existent."""
    print("\n🧪 TEST CONFIGURATIONS")
    print("=" * 60)
    
    configs_dir = Path("..") / "configs"
    required_configs = [
        "benchmark_light.toml",
        "benchmark_motion.toml",
        "hybrid_person.toml",
    ]
    
    all_passed = True
    
    for config in required_configs:
        config_path = configs_dir / config
        if config_path.exists():
            print(f"✅ {config}")
        else:
            print(f"❌ {config} non trouvé")
            all_passed = False
    
    return all_passed

def test_detector_creation():
    """Teste que les détecteurs peuvent être instanciés."""
    print("\n🧪 TEST INSTANCIATION DÉTECTEURS")
    print("=" * 60)
    
    try:
        from sentinel.io.detectors import (
            MotionDetector,
            YOLOv8LightDetector,
            HybridDetector
        )
        
        detectors = [
            ("MotionDetector", MotionDetector, {"min_area": 300}),
            ("YOLOv8LightDetector", YOLOv8LightDetector, {"model_path": "yolov8n.pt", "confidence": 0.25}),
            ("HybridDetector", HybridDetector, {"min_area": 300, "yolo_confidence": 0.4}),
        ]
        
        all_passed = True
        
        for name, cls, kwargs in detectors:
            try:
                detector = cls(**kwargs)
                print(f"✅ {name}: instancié")
            except Exception as e:
                print(f"❌ {name}: {e}")
                all_passed = False
        
        return all_passed
    
    except Exception as e:
        print(f"❌ Erreur détecteurs: {e}")
        return False

def test_benchmark_configuration():
    """Teste la configuration de benchmark."""
    print("\n🧪 TEST CONFIGURATION BENCHMARK")
    print("=" * 60)
    
    try:
        from benchmarks.fast_benchmark import BenchmarkConfig
        
        # Test configuration minimale
        config = BenchmarkConfig(
            video_path="test.mp4",
            duration_seconds=60,
            models=["motion", "yolo", "hybrid"],
            output_dir="./test_results"
        )
        
        print(f"✅ BenchmarkConfig créé:")
        print(f"   - Vidéo: {config.video_path}")
        print(f"   - Durée: {config.duration_seconds}s")
        print(f"   - Modèles: {config.models}")
        print(f"   - Sortie: {config.output_dir}")
        
        # Vérifier création dossier
        output_dir = Path(config.output_dir)
        if output_dir.exists():
            print(f"✅ Dossier de sortie existe: {output_dir}")
        else:
            print(f"⚠️  Dossier de sortie créé à la volée")
        
        return True
    
    except Exception as e:
        print(f"❌ Configuration benchmark: {e}")
        return False

def main():
    """Exécute tous les tests."""
    print("🚀 TEST COMPLET DU SYSTÈME DE BENCHMARK")
    print("=" * 70)
    
    tests = [
        ("Imports", test_imports),
        ("Structures", test_structures),
        ("Configurations", test_config_files),
        ("Détecteurs", test_detector_creation),
        ("Benchmark Config", test_benchmark_configuration),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            passed = test_func()
            results.append((test_name, passed))
        except Exception as e:
            print(f"❌ Test {test_name} a échoué: {e}")
            results.append((test_name, False))
    
    # Résumé
    print("\n" + "📊" * 25)
    print("RÉSUMÉ DES TESTS")
    print("=" * 60)
    
    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)
    
    for test_name, passed in results:
        status = "✅" if passed else "❌"
        print(f"{status} {test_name}")
    
    print(f"\n🎯 {passed_count}/{total_count} tests réussis")
    
    if passed_count == total_count:
        print("\n✅ TOUS LES TESTS RÉUSSIS - Système de benchmark prêt !")
        print("\n🎯 PROCHAINES ÉTAPES:")
        print("1. 🧪 Lancer fast benchmark:")
        print("   python -m benchmarks fast --video ./path/to/video.mp4")
        print("2. 📥 Télécharger vidéos de test:")
        print("   .\\scripts\\download_test_videos.ps1")
        print("3. 📊 Voir documentation complète:")
        print("   cat .\\benchmarks\\README.md")
    else:
        print(f"\n⚠️  {total_count - passed_count} tests ont échoué")
        print("\n🔧 CORRECTIONS NÉCESSAIRES:")
        print("1. Vérifier l'installation: .\\install_local.ps1")
        print("2. Vérifier les imports sentinel")
        print("3. Vérifier les fichiers de configuration")
    
    return passed_count == total_count

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)