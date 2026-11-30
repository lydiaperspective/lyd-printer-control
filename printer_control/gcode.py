"""Conservative static G-code preflight. Not a substitute for firmware limits."""
import re
from dataclasses import dataclass, asdict

WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)")
UNSUPPORTED_MOTION = {"G2", "G3", "G5", "G10", "G11", "G28.1", "G29", "G30"}
SAFE_NON_MOTION = {
    "G4", "G20", "G21", "G90", "G91", "M82", "M83",
    "M104", "M109", "M140", "M190", "M106", "M107", "M117",
    "M105", "M114", "M115", "M400", "M220", "M221", "M84",
    "M18", "M900",
}

@dataclass
class Issue:
    line: int
    severity: str
    code: str
    message: str

def _clean(line):
    line = re.sub(r"\([^)]*\)", "", line)
    return line.split(";", 1)[0].strip().upper()

def inspect_gcode(text, profile):
    issues = []
    bounds = profile["bounds"]
    x = y = z = e = 0.0
    xyz_absolute = True
    e_absolute = True
    metric = True
    seen_motion = False
    homed = set()
    line_count = 0
    max_e = float(profile.get("max_extrusion_per_move", 50.0))
    allow_unknown = bool(profile.get("allow_unknown_commands", False))
    max_hotend = float(profile.get("max_hotend_temp", 260))
    max_bed = float(profile.get("max_bed_temp", 100))

    def issue(n, severity, code, msg):
        issues.append(Issue(n, severity, code, msg))

    for n, raw in enumerate(text.splitlines(), 1):
        line_count += 1
        s = _clean(raw)
        if not s:
            continue
        s = re.sub(r"^N\d+\s*", "", s)
        s = s.split("*", 1)[0].strip()
        if not s:
            continue
        m = re.match(r"^([GMT]\d+(?:\.\d+)?|T\d+)", s)
        if not m:
            issue(n, "error", "unparsed", "Could not identify command; file rejected.")
            continue
        cmd = m.group(1)
        words = {k: float(v) for k, v in WORD.findall(s[len(cmd):])}

        if cmd in UNSUPPORTED_MOTION:
            issue(n, "error", "unsupported_motion", f"{cmd} motion cannot be safely bounded by this preflight.")
            continue
        if cmd == "G20":
            metric = False
            continue
        if cmd == "G21":
            metric = True
            continue
        if cmd == "G90":
            xyz_absolute = True
            continue
        if cmd == "G91":
            xyz_absolute = False
            continue
        if cmd == "M82":
            e_absolute = True
            continue
        if cmd == "M83":
            e_absolute = False
            continue
        if cmd == "G28":
            home = profile.get("home", {"x": 0, "y": 0, "z": 0})
            axes = {k for k in "XYZ" if re.search(rf"(?<![A-Z]){k}(?:\s|[-+]?\d|$)", s[len(cmd):])}
            if not axes:
                axes = set("XYZ")
            if "X" in axes:
                x = float(home.get("x", 0))
                homed.add("X")
            if "Y" in axes:
                y = float(home.get("y", 0))
                homed.add("Y")
            if "Z" in axes:
                z = float(home.get("z", 0))
                homed.add("Z")
            continue
        if cmd == "G92":
            if any(axis in words for axis in "XYZ"):
                issue(n, "error", "coordinate_reset",
                      "G92 X/Y/Z changes the logical coordinate frame and cannot be safely modeled.")
            if "E" in words:
                e = words["E"] * (1 if metric else 25.4)
            continue
        if cmd in ("G0", "G1"):
            seen_motion = True
            for axis in "XYZ":
                if axis in words and axis not in homed:
                    issue(n, "error", "not_homed", f"{axis} axis must be homed before it can be moved.")
            scale = 1.0 if metric else 25.4
            dest = {"X": x, "Y": y, "Z": z, "E": e}
            for axis in dest:
                if axis in words:
                    v = words[axis] * scale
                    absolute = e_absolute if axis == "E" else xyz_absolute
                    dest[axis] = v if absolute else dest[axis] + v
            for axis in "XYZ":
                if axis not in words:
                    continue
                key = axis.lower()
                value = dest[axis]
                lo, hi = bounds[f"{key}_min"], bounds[f"{key}_max"]
                if value < lo - 1e-6 or value > hi + 1e-6:
                    issue(n, "error", "out_of_bounds",
                          f"{axis} destination {value:.3f} mm is outside profile range {lo:g}..{hi:g} mm.")
            if "E" in words:
                delta = dest["E"] - e
                if delta > max_e:
                    issue(n, "error", "excess_extrusion",
                          f"Extrusion delta {delta:.3f} mm exceeds configured per-move limit {max_e:g} mm.")
            x, y, z, e = dest["X"], dest["Y"], dest["Z"], dest["E"]
            continue
        if cmd in ("M104", "M109") and words.get("S", words.get("R", 0)) > max_hotend:
            issue(n, "error", "hotend_temp", f"Hotend target exceeds profile maximum {max_hotend:g} C.")
            continue
        if cmd in ("M140", "M190") and words.get("S", words.get("R", 0)) > max_bed:
            issue(n, "error", "bed_temp", f"Bed target exceeds profile maximum {max_bed:g} C.")
            continue
        if cmd in SAFE_NON_MOTION:
            continue
        if cmd.startswith("T") and cmd[1:].isdigit():
            if int(cmd[1:]) >= int(profile.get("extruders", 1)):
                issue(n, "error", "invalid_tool", f"Tool {cmd} is not present in this profile.")
            continue
        issue(n, "warning" if allow_unknown else "error", "unknown_command",
              f"Command {cmd} is not in the preflight allowlist; semantics are not verified.")

    if not seen_motion:
        issue(0, "warning", "no_motion", "No G0/G1 motion commands were found.")
    errors = sum(i.severity == "error" for i in issues)
    warnings = sum(i.severity == "warning" for i in issues)
    return {"ok": errors == 0, "line_count": line_count, "errors": errors,
            "warnings": warnings, "issues": [asdict(i) for i in issues]}
