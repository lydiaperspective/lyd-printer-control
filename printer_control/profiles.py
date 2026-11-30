from copy import deepcopy
import math

# Conservative usable limits are intentionally smaller than the nominal R1+
# travel documented in the referenced firmware. Confirm against the real machine.
R1_PLUS = {
    "id": "robo3d-r1-plus",
    "name": "Robo 3D R1 Plus (reference)",
    "units": "mm",
    "bounds": {"x_min": 15.0, "x_max": 205.0, "y_min": 20.0, "y_max": 230.0,
               "z_min": 0.0, "z_max": 235.0},
    "home": {"x": 0.0, "y": 0.0, "z": 0.0},
    "nominal_travel": {"x": 240.0, "y": 254.0, "z": 240.0},
    "steps_per_mm": {"x": 80.0, "y": 80.0, "z": 800.0, "e": 723.38},
    "extruders": 1,
    "max_extrusion_per_move": 50.0,
    "max_hotend_temp": 260,
    "max_bed_temp": 100,
    "baudrate": 115200,
    "serial_port": "auto",
    "allow_unknown_commands": False,
}

def default_profiles():
    return [deepcopy(R1_PLUS)]

def validate_profile(profile):
    required = ("x_min", "x_max", "y_min", "y_max", "z_min", "z_max")
    bounds = profile.get("bounds", {})
    for key in required:
        if key not in bounds or not isinstance(bounds[key], (int, float)):
            raise ValueError(f"Missing numeric bound: {key}")
    for axis in "xyz":
        if not math.isfinite(float(bounds[f"{axis}_min"])) or not math.isfinite(float(bounds[f"{axis}_max"])) or bounds[f"{axis}_min"] >= bounds[f"{axis}_max"]:
            raise ValueError(f"Invalid {axis.upper()} range")
    if not 1 <= int(profile.get("extruders", 1)) <= 5:
        raise ValueError("Extruders must be between 1 and 5")
    if int(profile.get("baudrate", 0)) not in (9600, 19200, 38400, 57600, 115200, 250000):
        raise ValueError("Unsupported baud rate")
    return profile
