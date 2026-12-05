"""HUD minimaliste ne montrant que les boîtes de détection et l'historique des mouvements."""

import math

import cv2
import numpy as np


class MinimalHUD:
    """HUD ultra-simplifié: boîtes de détection + trails de mouvement seulement."""

    def __init__(self, title="SENTINEL | MINIMAL", on_command=None):
        self.title = title
        self.locked = None
        self.on_command = on_command
        self.tracks = []
        self._mouse_ready = False
        self.fps = 0
        self.latency = 0
        self.mode = "DAY"
        self.sweep_enabled = False

    def _mouse(self, event, x, y, _flags, _param):
        """Gestion simple de la souris: clic pour verrouiller une cible."""
        if event == cv2.EVENT_LBUTTONDOWN:
            # Trouver la piste la plus proche du clic
            closest = None
            min_dist = float("inf")

            for track in self.tracks:
                tx, ty, bw, bh = map(int, track.box)
                x0, y0 = tx - bw // 2, ty - bh // 2
                x1, y1 = x0 + bw, y0 + bh

                # Distance au centre de la boîte
                dist = math.hypot(x - tx, y - ty)
                if dist < min_dist and x0 <= x <= x1 and y0 <= y <= y1:
                    min_dist = dist
                    closest = track

            if closest:
                self.locked = closest.id
                if self.on_command:
                    self.on_command({"type": "lock_target", "target_id": closest.id})

    def render(
        self,
        frame,
        tracks,
        events=(),
        fps=0,
        latency=0,
        zones=(),
        lines=(),
        pois=(),
        status=None,
        camera_fov=(70.0, 43.0),
        camera_pose=None,
    ):
        """Rendu minimal: boîtes + trails de mouvement."""
        image = frame.copy()
        self.tracks = tracks
        self.fps = fps
        self.latency = latency

        h, w = image.shape[:2]

        # Couleurs
        color_normal = (70, 230, 170)  # Vert cyan
        color_locked = (50, 80, 255)  # Rouge
        color_overlay = (110, 110, 110)  # Gris pour zones/lignes/POIs

        # Zones, lignes et points d'interet (rendu discret, non bloquant)
        for zone in zones or ():
            polygon = zone.get("polygon", []) if isinstance(zone, dict) else []
            if len(polygon) < 3:
                continue
            points = np.array([[int(point[0]), int(point[1])] for point in polygon], dtype=np.int32)
            cv2.polylines(image, [points], True, color_overlay, 1, cv2.LINE_AA)
            if isinstance(zone, dict) and zone.get("name"):
                anchor = (int(points[0][0]), int(points[0][1]))
                cv2.putText(
                    image,
                    str(zone["name"]),
                    anchor,
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    color_overlay,
                    1,
                    cv2.LINE_AA,
                )

        for line in lines or ():
            if not isinstance(line, dict) or "start" not in line or "end" not in line:
                continue
            start = tuple(int(value) for value in line["start"])
            end = tuple(int(value) for value in line["end"])
            cv2.line(image, start, end, color_overlay, 1, cv2.LINE_AA)
            if line.get("name"):
                middle = ((start[0] + end[0]) // 2, (start[1] + end[1]) // 2)
                cv2.putText(
                    image,
                    str(line["name"]),
                    middle,
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    color_overlay,
                    1,
                    cv2.LINE_AA,
                )

        for poi in pois or ():
            if not isinstance(poi, dict) or "position" not in poi:
                continue
            position = tuple(int(value) for value in poi["position"])
            cv2.circle(image, position, 4, color_overlay, 1, cv2.LINE_AA)
            label = poi.get("name") or poi.get("kind") or "POI"
            cv2.putText(
                image,
                str(label),
                (position[0] + 6, position[1] - 4),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                color_overlay,
                1,
                cv2.LINE_AA,
            )

        # Dessiner les trails d'abord (en arrière-plan)
        for track in tracks:
            if len(track.history) > 1:
                # Créer une overlay transparente pour les trails
                overlay = image.copy()
                pts = [(int(x), int(y)) for x, y in track.history]

                # Dessiner le trail avec dégradé (plus récent = plus épais)
                for i in range(len(pts) - 1):
                    alpha = i / max(
                        1, len(pts) - 2
                    )  # 1.0 pour le plus ancien, 0.0 pour le plus récent
                    thickness = max(
                        1, int(3 * (1 - alpha))
                    )  # Plus épais pour les positions récentes
                    color = tuple(
                        int(c * (1 - alpha * 0.7)) for c in color_normal[:3]
                    )  # Plus foncé pour les anciennes positions
                    cv2.line(overlay, pts[i], pts[i + 1], color, thickness, cv2.LINE_AA)

                # Fusionner avec l'image principale
                cv2.addWeighted(overlay, 0.3, image, 0.7, 0, image)

        # Dessiner les boîtes de détection
        for track in tracks:
            x, y, bw, bh = map(int, track.box)
            x0, y0 = x - bw // 2, y - bh // 2

            # Choisir la couleur
            c = color_locked if track.id == self.locked else color_normal

            # Boîte avec coins accentués
            thickness = 2 if track.id == self.locked else 1
            cv2.rectangle(image, (x0, y0), (x0 + bw, y0 + bh), c, thickness)

            # Accentuer les coins
            corner_len = max(4, min(12, bw // 4, bh // 4))
            cv2.line(image, (x0, y0), (x0 + corner_len, y0), c, thickness + 1, cv2.LINE_AA)
            cv2.line(image, (x0, y0), (x0, y0 + corner_len), c, thickness + 1, cv2.LINE_AA)
            cv2.line(
                image, (x0 + bw, y0), (x0 + bw - corner_len, y0), c, thickness + 1, cv2.LINE_AA
            )
            cv2.line(
                image, (x0 + bw, y0), (x0 + bw, y0 + corner_len), c, thickness + 1, cv2.LINE_AA
            )
            cv2.line(
                image, (x0, y0 + bh), (x0 + corner_len, y0 + bh), c, thickness + 1, cv2.LINE_AA
            )
            cv2.line(
                image, (x0, y0 + bh), (x0, y0 + bh - corner_len), c, thickness + 1, cv2.LINE_AA
            )
            cv2.line(
                image,
                (x0 + bw, y0 + bh),
                (x0 + bw - corner_len, y0 + bh),
                c,
                thickness + 1,
                cv2.LINE_AA,
            )
            cv2.line(
                image,
                (x0 + bw, y0 + bh),
                (x0 + bw, y0 + bh - corner_len),
                c,
                thickness + 1,
                cv2.LINE_AA,
            )

            # Étiquette avec ID et confiance
            label = f"ID:{track.id} {track.confidence:.0%}"
            text_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)[0]

            # Rectangle derrière le texte
            text_bg = (x0, max(0, y0 - text_size[1] - 4))
            cv2.rectangle(
                image,
                (text_bg[0], text_bg[1]),
                (text_bg[0] + text_size[0] + 6, text_bg[1] + text_size[1] + 4),
                (20, 20, 20),
                -1,
            )

            # Texte
            cv2.putText(
                image, label, (x0 + 3, y0 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA
            )

            # Flèche de direction calculée depuis les deux dernières positions
            if len(track.history) >= 2:
                prev_x, prev_y = track.history[-2]
                vx, vy = x - prev_x, y - prev_y
                speed = math.hypot(vx, vy)
                if speed > 1:  # Seuil minimal de mouvement
                    end_x = int(x + vx * 3)
                    end_y = int(y + vy * 3)
                    cv2.arrowedLine(image, (x, y), (end_x, end_y), c, 1, cv2.LINE_AA, tipLength=0.3)

        # En-tête simple avec FPS et latence
        header = f"FPS: {fps:.1f} | INF: {latency:.1f}ms | TRACKS: {len(tracks)}"
        cv2.putText(
            image, header, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 220, 190), 1, cv2.LINE_AA
        )

        # Statut compact (santé du noeud/source et ressources)
        if status:
            parts = []
            if status.get("node_ok") is False:
                parts.append("NODE:LOST")
            if status.get("source_ok") is False:
                parts.append("SRC:LOST")
            arduino_status = status.get("arduino_status")
            if arduino_status and arduino_status != "DISCONNECTED":
                parts.append(f"ARD:{arduino_status}")
            memory_mb = status.get("process_memory_mb")
            if memory_mb:
                parts.append(f"RSS:{memory_mb:.0f}MB")
            if status.get("sweep"):
                parts.append("SWEEP")
            heading = status.get("compass_heading_deg")
            if heading is not None:
                parts.append(f"HDG:{heading:.0f}")
            if parts:
                cv2.putText(
                    image,
                    " | ".join(parts),
                    (10, h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.42,
                    (150, 210, 190),
                    1,
                    cv2.LINE_AA,
                )

        # Pose camera compacte (pan/tilt, cap et FOV)
        if camera_pose:
            parts = []
            if camera_pose.get("pan_deg") is not None:
                parts.append(f"PAN:{camera_pose['pan_deg']:.0f}")
            if camera_pose.get("tilt_deg") is not None:
                parts.append(f"TILT:{camera_pose['tilt_deg']:.0f}")
            if camera_pose.get("compass_heading_deg") is not None:
                parts.append(f"HDG:{camera_pose['compass_heading_deg']:.0f}")
            parts.append(f"FOV:{camera_fov[0]:.0f}x{camera_fov[1]:.0f}")
            pose_text = " ".join(parts)
            text_size = cv2.getTextSize(pose_text, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)[0]
            cv2.putText(
                image,
                pose_text,
                (w - text_size[0] - 10, 42),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (150, 210, 190),
                1,
                cv2.LINE_AA,
            )

        # Indicateur de verrouillage
        if self.locked:
            lock_text = f"LOCKED: {self.locked}"
            text_size = cv2.getTextSize(lock_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
            cv2.putText(
                image,
                lock_text,
                (w - text_size[0] - 10, 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color_locked,
                1,
                cv2.LINE_AA,
            )

        # Indicateur d'alerte si événements récents
        if events:
            last_event = (
                events[-1] if isinstance(events[-1], dict) else {"message": str(events[-1])}
            )
            if (
                "ALERTE" in str(last_event.get("level", ""))
                or "intrusion" in str(last_event.get("message", "")).lower()
            ):
                alert_text = "ALERT"
                text_size = cv2.getTextSize(alert_text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
                cv2.putText(
                    image,
                    alert_text,
                    (w // 2 - text_size[0] // 2, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2,
                    cv2.LINE_AA,
                )

        return image

    def show(self, frame):
        """Afficher la frame."""
        if not self._mouse_ready:
            cv2.namedWindow(self.title)
            cv2.setMouseCallback(self.title, self._mouse)
            self._mouse_ready = True

        cv2.imshow(self.title, frame)
        key = cv2.waitKey(1) & 0xFF

        # Gestion des touches simples
        if key == 27:  # ESC - déverrouiller
            if self.locked and self.on_command:
                self.on_command({"type": "unlock_target"})
            self.locked = None
        elif key == ord("q"):  # Q - quitter
            return ord("q")
        elif key == ord("x"):  # X - arrêt d'urgence
            if self.on_command:
                self.on_command({"type": "emergency_stop"})
            self.locked = None

        return key
