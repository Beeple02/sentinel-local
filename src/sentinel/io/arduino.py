"""Optional line protocol bridge. Missing serial hardware degrades to a logging stub."""

import logging
import time
import zlib

log = logging.getLogger(__name__)


def encode(seq, command):
    body = f"1,{seq},{command}"
    checksum = zlib.crc32(body.encode()) & 0xFFFFFFFF
    return f"${body},{checksum:08X}\n"


class ArduinoBridge:
    def __init__(self, port=None, baud=115200, max_backoff=8.0):
        self.ser = None
        self.port = port
        self.baud = baud
        self.max_backoff = max_backoff
        self._backoff = 0.25
        self._next_connect = 0.0
        self.seq = 0
        self.last_reply = None
        self.ack_count = 0
        self.telemetry = None
        self._next_status_request = 0.0
        self._connect()

    @property
    def status(self):
        if self.ser:
            return "CONNECTED"
        return "RECONNECTING" if self.port else "SIMULATOR"

    def _connect(self):
        if not self.port or self.ser or time.monotonic() < self._next_connect:
            return bool(self.ser)
        try:
            import serial

            self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
            self._backoff = 0.25
            log.info("Arduino connected on %s", self.port)
            return True
        except (ImportError, OSError) as exc:
            log.warning("Arduino unavailable (%s); retrying", exc)
            self._next_connect = time.monotonic() + self._backoff
            self._backoff = min(self.max_backoff, self._backoff * 2)
            return False

    def _disconnect(self, exc):
        log.warning("Arduino disconnected (%s); retrying", exc)
        if self.ser:
            try:
                self.ser.close()
            except OSError:
                pass
        self.ser = None
        self._next_connect = time.monotonic() + self._backoff
        self._backoff = min(self.max_backoff, self._backoff * 2)

    def command(self, text):
        self.seq += 1
        line = encode(self.seq, text)
        self._connect()
        if self.ser:
            try:
                self.ser.write(line.encode())
            except OSError as exc:
                self._disconnect(exc)
        else:
            log.info("Arduino simulated command %s", line.strip())

    def heartbeat(self):
        self.command("HB")

    def poll(self):
        """Read checksummed replies and request optional pose/sensor telemetry."""
        self._connect()
        if not self.ser:
            return []
        replies = []
        try:
            while getattr(self.ser, "in_waiting", 0):
                line = self.ser.readline().decode("ascii", errors="replace").strip()
                if not line.startswith("!"):
                    continue
                fields = line[1:].split(",")
                if len(fields) not in (4, 8):
                    continue
                body = ",".join(fields[:-1])
                try:
                    checksum = int(fields[-1], 16)
                except ValueError:
                    continue
                if zlib.crc32(body.encode()) & 0xFFFFFFFF != checksum:
                    continue
                try:
                    sequence = int(fields[1])
                except ValueError:
                    continue
                if len(fields) == 4:
                    reply = {"version": fields[0], "sequence": sequence, "status": fields[2]}
                else:
                    if fields[2] != "STATUS" or fields[6] not in ("OK", "NO_COMPASS"):
                        continue
                    try:
                        pan, tilt = int(fields[3]), int(fields[4])
                        heading = None if fields[5] == "NA" else float(fields[5])
                    except ValueError:
                        continue
                    if not 0 <= pan <= 180 or not 0 <= tilt <= 180:
                        continue
                    if heading is not None and (not 0 <= heading < 360):
                        continue
                    reply = {
                        "version": fields[0],
                        "sequence": sequence,
                        "status": fields[2],
                        "pan_deg": pan,
                        "tilt_deg": tilt,
                        "heading_deg": heading,
                        "sensor_status": fields[6],
                    }
                    self.telemetry = {
                        "pan_deg": pan,
                        "tilt_deg": tilt,
                        "heading_deg": heading,
                        "sensor_status": fields[6],
                        "received_at": time.monotonic(),
                    }
                self.last_reply = reply
                self.ack_count += 1
                replies.append(reply)
            now = time.monotonic()
            if now >= self._next_status_request:
                self.command("STATUS")
                self._next_status_request = now + 1.0
        except OSError as exc:
            self._disconnect(exc)
        return replies

    @property
    def sensor_status(self):
        if self.status == "SIMULATOR":
            return "SIMULATOR"
        if not self.ser:
            return "UNAVAILABLE"
        if not self.telemetry:
            return "PENDING"
        if time.monotonic() - self.telemetry["received_at"] > 3.0:
            return "STALE"
        return self.telemetry["sensor_status"]

    def close(self):
        if self.ser:
            self.ser.close()
            self.ser = None
