import threading
import time
import serial
from serial.tools import list_ports

class PrinterController:
    def __init__(self):
        self.lock = threading.RLock()
        self.serial = None
        self.status = {"connected": False, "printing": False, "paused": False,
                       "job": None, "progress": 0, "error": None}
        self.cancel_event = threading.Event()
        self.pause_event = threading.Event()
        self.worker = None

    def ports(self):
        return [{"device": p.device, "description": p.description} for p in list_ports.comports()]

    def connect(self, port, baudrate=115200):
        with self.lock:
            if self.serial and self.serial.is_open:
                self.serial.close()
            self.serial = serial.Serial(port, baudrate=int(baudrate), timeout=2, write_timeout=5)
            time.sleep(2)
            self.serial.reset_input_buffer()
            self.status.update(connected=True, error=None)
        return self.status

    def disconnect(self):
        with self.lock:
            if self.status["printing"]:
                raise RuntimeError("Stop the active job before disconnecting.")
            if self.serial and self.serial.is_open:
                self.serial.close()
            self.status["connected"] = False

    def command(self, command):
        if "\n" in command or "\r" in command:
            raise ValueError("Only one command per request is accepted.")
        with self.lock:
            if not self.serial or not self.serial.is_open:
                raise RuntimeError("Printer is not connected.")
            self.serial.write((command.strip() + "\n").encode("ascii", "strict"))
            self.serial.flush()
            return self._read_response()

    def _read_response(self):
        lines = []
        deadline = time.time() + 10
        while time.time() < deadline:
            raw = self.serial.readline()
            if not raw:
                continue
            line = raw.decode("utf-8", "replace").strip()
            if line:
                lines.append(line)
            if line.lower().startswith("ok"):
                return lines
            if line.lower().startswith("error"):
                raise RuntimeError(line)
        raise TimeoutError("Printer did not acknowledge the command.")

    def start_job(self, path, validation):
        if not validation["ok"]:
            raise ValueError("G-code failed preflight.")
        with self.lock:
            if not self.serial or not self.serial.is_open:
                raise RuntimeError("Printer is not connected.")
            if self.status["printing"]:
                raise RuntimeError("A print is already running.")
            self.cancel_event.clear()
            self.pause_event.clear()
            self.status.update(printing=True, paused=False, job=path.name,
                               progress=0, error=None)
            self.worker = threading.Thread(target=self._stream, args=(path,), daemon=True)
            self.worker.start()

    def _stream(self, path):
        try:
            lines = [line for line in path.read_text(errors="replace").splitlines()
                     if line.strip() and not line.lstrip().startswith(";")]
            total = max(len(lines), 1)
            for index, line in enumerate(lines):
                if self.cancel_event.is_set():
                    break
                while self.pause_event.is_set() and not self.cancel_event.is_set():
                    time.sleep(0.1)
                if self.cancel_event.is_set():
                    break
                cleaned = line.split(";", 1)[0].strip()
                if not cleaned:
                    continue
                with self.lock:
                    if not self.serial or not self.serial.is_open:
                        raise RuntimeError("Serial connection lost.")
                    self.serial.write((cleaned + "\n").encode("ascii", "strict"))
                    self.serial.flush()
                    self._read_response()
                    self.status["progress"] = int((index + 1) * 100 / total)
            if self.cancel_event.is_set():
                # Do not assume firmware-specific pause semantics; send feed hold.
                try:
                    with self.lock:
                        self.serial.write(b"!\n")
                        self.serial.flush()
                except Exception:
                    pass
            self.status["progress"] = 100 if not self.cancel_event.is_set() else self.status["progress"]
        except Exception as exc:
            self.status["error"] = str(exc)
        finally:
            self.status.update(printing=False, paused=False, job=None)

    def pause(self):
        if not self.status["printing"]:
            raise RuntimeError("No active print.")
        self.pause_event.set()
        self.status["paused"] = True

    def resume(self):
        self.pause_event.clear()
        self.status["paused"] = False

    def cancel(self):
        self.cancel_event.set()
        self.pause_event.clear()
