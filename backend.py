"""Lightweight local-network PCM receiver and Linux virtual-microphone bridge."""
from __future__ import annotations

import array
import ctypes
import ctypes.util
import math
import os
import queue
import secrets
import shutil
import socket
import subprocess
import threading
import time

PORT = 47832
DISCOVERY_PORT = 47831
SAMPLE_RATE = 48000
CHANNELS = 1
TOKEN_BYTES = 16
HEADER_BYTES = TOKEN_BYTES + 4  # 16-byte pairing token, then a 32-bit sequence number.


class PulseOutput:
    """Write PCM directly to a PipeWire/PulseAudio virtual sink."""

    class SampleSpec(ctypes.Structure):
        _fields_ = [("format", ctypes.c_int), ("rate", ctypes.c_uint), ("channels", ctypes.c_ubyte)]

    def __init__(self, sink_name: str) -> None:
        library = ctypes.util.find_library("pulse-simple")
        if not library:
            raise RuntimeError("libpulse-simple was not found. Install the PulseAudio client libraries.")
        self.lib = ctypes.CDLL(library)
        self.lib.pa_simple_new.restype = ctypes.c_void_p
        self.lib.pa_simple_new.argtypes = [
            ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p,
            ctypes.c_char_p, ctypes.POINTER(self.SampleSpec), ctypes.c_void_p,
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
        ]
        self.lib.pa_simple_write.restype = ctypes.c_int
        self.lib.pa_simple_write.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_int)]
        self.lib.pa_simple_free.argtypes = [ctypes.c_void_p]
        spec = self.SampleSpec(3, SAMPLE_RATE, CHANNELS)  # PulseAudio PA_SAMPLE_S16LE.
        error = ctypes.c_int()
        self.handle = self.lib.pa_simple_new(
            None, b"Tuk Mic", 1, sink_name.encode(), b"Phone microphone",
            ctypes.byref(spec), None, None, ctypes.byref(error),
        )
        if not self.handle:
            raise RuntimeError(f"Could not open the virtual mic playback stream (PulseAudio error {error.value}).")

    def write(self, frame: bytes) -> None:
        data = ctypes.create_string_buffer(frame, len(frame))
        error = ctypes.c_int()
        if self.lib.pa_simple_write(self.handle, data, len(frame), ctypes.byref(error)) < 0:
            raise RuntimeError(f"PulseAudio write failed (error {error.value}).")

    def close(self) -> None:
        if self.handle:
            self.lib.pa_simple_free(self.handle)
            self.handle = None


class PhoneMicReceiver:
    """Receive authenticated 48 kHz PCM frames and expose them as the PC mic."""

    def __init__(self, token: str, port: int = PORT) -> None:
        self.token = bytes.fromhex(token)
        if len(self.token) != TOKEN_BYTES:
            raise ValueError("The Tuk Mic connection code must be 32 hexadecimal characters.")
        self.port = port
        self.running = False
        self.sock: socket.socket | None = None
        self.frames: queue.Queue[bytes] = queue.Queue(maxsize=30)
        self.last_packet = 0.0
        self.phone_ip = ""
        self.level = 0
        self.module_id: str | None = None
        self.previous_source: str | None = None
        self.output: PulseOutput | None = None
        self.receiver_thread: threading.Thread | None = None
        self.player_thread: threading.Thread | None = None
        self.discovery_thread: threading.Thread | None = None
        self._broadcast_socket: socket.socket | None = None
        self.error = ""
        self._lock = threading.Lock()
        self.sink_name = f"tukmic_{os.getpid()}_{secrets.token_hex(3)}"

    @staticmethod
    def _run(args: list[str], check: bool = True) -> str:
        result = subprocess.run(args, capture_output=True, text=True, timeout=4)
        if check and result.returncode:
            raise RuntimeError(result.stderr.strip() or f"Command failed: {args[0]}")
        return result.stdout.strip()

    def start(self) -> None:
        if not shutil.which("pactl"):
            raise RuntimeError("pactl was not found. Tuk Mic needs PipeWire/PulseAudio with pactl installed.")
        if self.running:
            return
        try:
            self.previous_source = self._run(["pactl", "get-default-source"])
            self.module_id = self._run([
                "pactl", "load-module", "module-null-sink",
                f"sink_name={self.sink_name}",
                "sink_properties=device.description=Tuk_Mic_Phone",
            ])
            self._run(["pactl", "set-default-source", self.sink_name + ".monitor"])
            self.output = PulseOutput(self.sink_name)
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(("0.0.0.0", self.port))
            self.sock.settimeout(0.2)
            self.running = True
            self.receiver_thread = threading.Thread(target=self._receive, daemon=True, name="tuk-mic-udp")
            self.player_thread = threading.Thread(target=self._play, daemon=True, name="tuk-mic-audio")
            self.discovery_thread = threading.Thread(target=self._announce, daemon=True, name="tuk-mic-discovery")
            self.receiver_thread.start()
            self.player_thread.start()
            self.discovery_thread.start()
        except Exception:
            self._cleanup_audio()
            raise

    def _receive(self) -> None:
        while self.running:
            try:
                packet, address = self.sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                break
            if len(packet) <= HEADER_BYTES or packet[:TOKEN_BYTES] != self.token:
                continue
            frame = packet[HEADER_BYTES:]
            if len(frame) % 2:
                continue
            try:
                self.frames.put_nowait(frame)
            except queue.Full:
                try:
                    self.frames.get_nowait()
                    self.frames.put_nowait(frame)
                except (queue.Empty, queue.Full):
                    pass
            samples = array.array("h")
            samples.frombytes(frame)
            if samples:
                rms = math.sqrt(sum(sample * sample for sample in samples) / len(samples))
                with self._lock:
                    self.last_packet = time.monotonic()
                    self.phone_ip = address[0]
                    self.level = min(100, int(rms * 100 / 12000))

    def _announce(self) -> None:
        self._broadcast_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._broadcast_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        message = f"TUKMIC1:{self.token.hex()}:{self.port}".encode("ascii")
        while self.running:
            try:
                self._broadcast_socket.sendto(message, ("255.255.255.255", DISCOVERY_PORT))
            except OSError:
                if self.running:
                    self.error = "Could not announce Tuk Mic on the local Wi-Fi. Check the firewall."
                break
            time.sleep(1)

    def _play(self) -> None:
        while self.running:
            try:
                frame = self.frames.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                self.output.write(frame)
            except Exception as error:
                self.error = str(error)
                self.running = False
                break

    def status(self) -> tuple[bool, str, int, str]:
        with self._lock:
            connected = self.running and time.monotonic() - self.last_packet < 1.5
            return connected, self.phone_ip, self.level, self.error

    def stop(self) -> None:
        self.running = False
        if self.sock:
            self.sock.close()
            self.sock = None
        if self._broadcast_socket:
            self._broadcast_socket.close()
            self._broadcast_socket = None
        for thread in (self.receiver_thread, self.player_thread):
            if thread and thread.is_alive():
                thread.join(timeout=0.5)
        self._cleanup_audio()

    def _cleanup_audio(self) -> None:
        if self.output:
            self.output.close()
            self.output = None
        if self.previous_source and self.previous_source != self.sink_name + ".monitor":
            try:
                current = self._run(["pactl", "get-default-source"], check=False)
                if current == self.sink_name + ".monitor":
                    self._run(["pactl", "set-default-source", self.previous_source], check=False)
            except Exception:
                pass
        if self.module_id:
            try:
                self._run(["pactl", "unload-module", self.module_id], check=False)
            except Exception:
                pass
            self.module_id = None


def local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
