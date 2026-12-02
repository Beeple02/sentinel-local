#!/usr/bin/env python3
"""
Test rapide du systeme de benchmark Sentinel.
Verifie que les imports fonctionnent et que les structures sont correctes.
"""

import sys
import os
from pathlib import Path

# Ajouter le chemin du projet
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_imports():
    """Teste que tous les imports necessaires fonctionnent."""
    print("[TEST] TEST IMPORTS")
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
                print(f"[OK] {module}: {expected_imports}")
            elif module == "sentinel.io.detectors":
                from sentinel.io.detectors import MotionDetector, YOLOv8LightDetector, HybridDetector
                print(f"[OK] {module}: {expected_imports}")
            elif module == "benchmarks.fast_benchmark":
                from benchmarks.fast_benchmark import FastBenchmark, BenchmarkConfig
                print(f"[OK] {module}: {expected_imports}")
            elif module == "benchmarks.slow_benchmark":
                from benchmarks.slow_benchmark import ComprehensiveBenchmark, Scenario
                print(f"[OK] {module}: {expected_imports}")
        except ImportError as e:
            print(f"[ERROR] {module}: {e}")
            all_passed = False
    
    return all_passed

def test_structures():
    """Teste que les structures de donnees sont correctes."""
    print("\n[TEST] TEST STRUCTURES")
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
                print(f"[OK] {name}: dataclass valide")
                # Verifier champs essentiels
                fields = [f.name for f in cls.__dataclass_fields__.values()]
                print(f"   Champs: {', '.join(fields[:5])}...")
            else:
                print(f"[ERROR] {name}: n'est pas un dataclass")
                all_passed = False
        
        return all_passed
    
    except Exception as e:
        print(f"[ERROR] Erreur structures: {e}")
        return False

def test_config_files():
    """Teste que les fichiers de configuration existent."""
    print("\n[TEST] TEST CONFIGURATIONS")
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
            print(f"[OK] {config}")
        else:
            print(f"[ERROR] {config} non trouve")
            all_passed = False
    
    return all_passed

def test_detector_creation():
    """Teste que les detecteurs peuvent etre instancies."""
    print("\n[TEST] TEST INSTANCIATION DETECTEURS")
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
                print(f"[OK] {name}: instancie")
            except Exception as e:
                print(f"[ERROR] {name}: {e}")
                all_passed = False
        
        return all_passed
    
    except Exception as e:
        print(f"[ERROR] Erreur detecteurs: {e}")
        return False

def test_benchmark_configuration():
    """Teste la configuration de benchmark."""
    print("\n[TEST] TEST CONFIGURATION BENCHMARK")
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
        
        print(f"[OK] BenchmarkConfig cree:")
        print(f"   - Video: {config.video_path}")
        print(f"   - Duree: {config.duration_seconds}s")
        print(f"   - Modeles: {config.models}")
        print(f"   - Sortie: {config.output_dir}")
        
        # Verifier creation dossier
        output_dir = Path(config.output_dir)
        if output_dir.exists():
            print(f"[OK] Dossier de sortie existe: {output_dir}")
        else:
            print(f"[WARN]  Dossier de sortie cree a la volee")
        
        return True
    
    except Exception as e:
        print(f"[ERROR] Configuration benchmark: {e}")
        return False

def main():
    """Execute tous les tests."""
    print("[START] TEST COMPLET DU SYSTEME DE BENCHMARK")
    print("=" * 70)
    
    tests = [
        ("Imports", test_imports),
        ("Structures", test_structures),
        ("Configurations", test_config_files),
        ("Detecteurs", test_detector_creation),
        ("Benchmark Config", test_benchmark_configuration),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            passed = test_func()
            results.append((test_name, passed))
        except Exception as e:
            print(f"[ERROR] Test {test_name} a echoue: {e}")
            results.append((test_name, False))
    
    # Resume
    print("\n" + "[METRICS]" * 25)
    print("RESUME DES TESTS")
    print("=" * 60)
    
    passed_count = sum(1 for _, passed in results if passed)
    total_count = len(results)
    
    for test_name, passed in results:
        status = "[OK]" if passed else "[ERROR]"
        print(f"{status} {test_name}")
    
    print(f"\n[TARGET] {passed_count}/{total_count} tests reussis")
    
    if passed_count == total_count:
        print("\n[OK] TOUS LES TESTS REUSSIS - Systeme de benchmark pret !")
        print("\n[TARGET] PROCHAINES ETAPES:")
        print("1. [TEST] Lancer fast benchmark:")
        print("   python -m benchmarks fast --video ./path/to/video.mp4")
        print("2. [DOWNLOAD] Telecharger videos de test:")
        print("   .\\scripts\\download_test_videos.ps1")
        print("3. [METRICS] Voir documentation complete:")
        print("   cat .\\benchmarks\\README.md")
    else:
        print(f"\n[WARN]  {total_count - passed_count} tests ont echoue")
        print("\n[TOOL] CORRECTIONS NECESSAIRES:")
        print("1. Verifier l'installation: .\\install_local.ps1")
        print("2. Verifier les imports sentinel")
        print("3. Verifier les fichiers de configuration")
    
    return passed_count == total_count

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)