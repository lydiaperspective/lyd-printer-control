import os
import re
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename
from .gcode import inspect_gcode
from .profiles import validate_profile
from .serial_controller import PrinterController
from .storage import JOBS_DIR, init_storage, load_profiles, save_profiles

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
controller = PrinterController()
init_storage()

def active_profile():
    return load_profiles()[0]

@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

@app.get("/api/status")
def status():
    return jsonify({**controller.status, "ports": controller.ports(),
                    "profile": active_profile()["name"]})

@app.get("/api/profiles")
def profiles():
    return jsonify(load_profiles())

@app.put("/api/profiles")
def update_profiles():
    data = request.get_json(force=True)
    if not isinstance(data, list) or not data:
        return jsonify(error="At least one profile is required."), 400
    try:
        for p in data:
            validate_profile(p)
        save_profiles(data)
        return jsonify(data)
    except (ValueError, TypeError) as exc:
        return jsonify(error=str(exc)), 400

@app.post("/api/connect")
def connect():
    data = request.get_json(force=True)
    port = data.get("port")
    if not port:
        return jsonify(error="Select a serial port."), 400
    try:
        return jsonify(controller.connect(port, data.get("baudrate", active_profile()["baudrate"])))
    except Exception as exc:
        return jsonify(error=str(exc)), 400

@app.post("/api/disconnect")
def disconnect():
    try:
        controller.disconnect()
        return jsonify(ok=True)
    except Exception as exc:
        return jsonify(error=str(exc)), 400

@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith((".gcode", ".gco", ".gc")):
        return jsonify(error="Upload a .gcode, .gco or .gc file."), 400
    name = secure_filename(f.filename)
    if not name:
        return jsonify(error="Invalid filename."), 400
    path = JOBS_DIR / name
    if path.exists():
        stem, suffix = path.stem, path.suffix
        i = 1
        while (JOBS_DIR / f"{stem}-{i}{suffix}").exists():
            i += 1
        path = JOBS_DIR / f"{stem}-{i}{suffix}"
    f.save(path)
    report = inspect_gcode(path.read_text(errors="replace"), active_profile())
    return jsonify(name=path.name, report=report), (201 if report["ok"] else 422)

@app.get("/api/jobs")
def jobs():
    result = []
    for p in sorted(JOBS_DIR.iterdir()):
        if p.is_file():
            result.append({"name": p.name, "size": p.stat().st_size})
    return jsonify(result)

@app.post("/api/jobs/<name>/validate")
def validate_job(name):
    path = JOBS_DIR / secure_filename(name)
    if not path.is_file():
        return jsonify(error="Job not found."), 404
    return jsonify(inspect_gcode(path.read_text(errors="replace"), active_profile()))

@app.post("/api/jobs/<name>/print")
def print_job(name):
    path = JOBS_DIR / secure_filename(name)
    if not path.is_file():
        return jsonify(error="Job not found."), 404
    report = inspect_gcode(path.read_text(errors="replace"), active_profile())
    if not report["ok"]:
        return jsonify(error="Preflight failed.", report=report), 422
    try:
        controller.start_job(path, report)
        return jsonify(ok=True, report=report)
    except Exception as exc:
        return jsonify(error=str(exc)), 400

@app.post("/api/print/<action>")
def print_action(action):
    try:
        if action == "pause":
            controller.pause()
        elif action == "resume":
            controller.resume()
        elif action == "cancel":
            controller.cancel()
        else:
            return jsonify(error="Unknown action."), 404
        return jsonify(ok=True)
    except Exception as exc:
        return jsonify(error=str(exc)), 400

@app.post("/api/command")
def command():
    data = request.get_json(force=True)
    cmd = str(data.get("command", "")).strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9. +\-]*", cmd):
        return jsonify(error="Invalid command format."), 400
    report = inspect_gcode(cmd + "\n", active_profile())
    if not report["ok"]:
        return jsonify(error="Command blocked by profile preflight.", report=report), 422
    try:
        return jsonify(response=controller.command(cmd))
    except Exception as exc:
        return jsonify(error=str(exc)), 400

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
