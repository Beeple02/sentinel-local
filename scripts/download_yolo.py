"""Télécharge le modèle YOLOv8n pour le détecteur hybride."""

import urllib.request
from pathlib import Path

def download_yolov8n():
    """Télécharge YOLOv8n.pt depuis ultralytics."""
    url = "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt"
    output_path = Path("yolov8n.pt")
    
    print(f"Téléchargement de YOLOv8n depuis {url}...")
    
    try:
        # Télécharger le fichier
        urllib.request.urlretrieve(url, output_path)
        
        # Vérifier que le fichier n'est pas vide
        file_size = output_path.stat().st_size
        if file_size > 1000000:  # > 1MB
            print(f"[OK] YOLOv8n téléchargé avec succès ({file_size/1024/1024:.1f} MB)")
            print(f"Emplacement: {output_path.absolute()}")
            return True
        else:
            print(f"[WARN]  Fichier trop petit ({file_size} bytes), peut-être corrompu")
            output_path.unlink(missing_ok=True)
            return False
            
    except Exception as e:
        print(f"[ERROR] Erreur de téléchargement: {e}")
        return False

def main():
    """Fonction principale."""
    print("=" * 50)
    print("  TÉLÉCHARGEMENT MODÈLE YOLOv8n")
    print("=" * 50)
    print()
    print("Ce modèle est nécessaire pour:")
    print("  - Détecteur hybride (motion + YOLO)")
    print("  - Meilleure reconnaissance de personnes")
    print("  - Objectif: 15-20 FPS avec bonne précision")
    print()
    
    if Path("yolov8n.pt").exists():
        file_size = Path("yolov8n.pt").stat().st_size
        print(f"[OK] Modèle déjà présent: yolov8n.pt ({file_size/1024/1024:.1f} MB)")
        print("Pas besoin de re-télécharger.")
        return True
    
    print("Téléchargement en cours (environ 6MB)...")
    success = download_yolov8n()
    
    if success:
        print()
        print("=" * 50)
        print("  TÉLÉCHARGEMENT RÉUSSI!")
        print("=" * 50)
        print()
        print("Pour tester le détecteur hybride:")
        print("  .venv\\Scripts\\python.exe -m sentinel.cli run --config configs\\hybrid_person.toml")
        print()
    else:
        print()
        print("=" * 50)
        print("  TÉLÉCHARGEMENT ÉCHOUÉ")
        print("=" * 50)
        print()
        print("Solutions alternatives:")
        print("1. Téléchargez manuellement depuis:")
        print("   https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt")
        print("2. Placez-le dans le dossier sentinel-local")
        print("3. Essayez avec --source synthetic pour tester sans modèle")
        print()
    
    return success

if __name__ == "__main__":
    main()