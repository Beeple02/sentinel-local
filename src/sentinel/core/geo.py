"""Pinhole camera geometry helpers; angles are relative to the optical axis."""

import math


def pixel_to_angles(px, py, width, height, fov_h=70.0, fov_v=43.0):
    return ((px - width / 2) / width * fov_h, (height / 2 - py) / height * fov_v)


def angles_to_pixel(azimuth, elevation, width, height, fov_h=70.0, fov_v=43.0):
    return (width / 2 + azimuth / fov_h * width, height / 2 - elevation / fov_v * height)


def estimate_distance(pixel_height, image_height, reference_height=1.7, fov_v=43.0):
    if pixel_height <= 0 or image_height <= 0:
        return None
    focal_px = image_height / (2 * math.tan(math.radians(fov_v / 2)))
    return reference_height * focal_px / pixel_height


def calibrate_camera(pixel_height, distance_m, object_height_m, image_width, image_height):
    """Estimate pinhole focal length and FOV from a known object in one image."""
    try:
        pixel_height, distance_m, object_height_m, image_width, image_height = map(
            float, (pixel_height, distance_m, object_height_m, image_width, image_height)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("calibration measurements must be numeric") from exc
    values = (pixel_height, distance_m, object_height_m, image_width, image_height)
    if any(not math.isfinite(value) or value <= 0 for value in values):
        raise ValueError("calibration dimensions, object size, and distance must be positive")
    if pixel_height > image_height:
        raise ValueError("measured object pixel height cannot exceed image height")
    focal_px = pixel_height * distance_m / object_height_m
    fov_h = math.degrees(2 * math.atan(image_width / (2 * focal_px)))
    fov_v = math.degrees(2 * math.atan(image_height / (2 * focal_px)))
    return focal_px, fov_h, fov_v


def relative_to_absolute(
    azimuth, elevation, pan_deg=90, tilt_deg=90, heading_offset_deg=0, elevation_offset_deg=0
):
    """Apply commanded mount pose and mounting offsets to optical-axis angles."""
    heading = (heading_offset_deg + pan_deg - 90 + azimuth) % 360
    elevation_absolute = elevation_offset_deg + tilt_deg - 90 + elevation
    return heading, elevation_absolute
