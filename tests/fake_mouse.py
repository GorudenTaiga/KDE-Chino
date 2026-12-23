"""Mouse tiruan lewat protokol org_kde_kwin_fake_input. Hanya untuk sesi uji: KWin asli menolaknya."""
import socket
import struct
import time

LEFT, MIDDLE = 0x110, 0x112
REGISTRY, SYNC, INPUT = 2, 3, 4


class Mouse:
    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.settimeout(5)
        self.socket.connect(str(path))
        self._send(1, 1, struct.pack("<I", REGISTRY))
        self._send(1, 0, struct.pack("<I", SYNC))
        name, version = self._find()
        text = b"org_kde_kwin_fake_input\0"
        self._send(REGISTRY, 0, struct.pack("<II", name, len(text)) + text + struct.pack("<II", min(version, 4), INPUT))
        self._send(INPUT, 0, (struct.pack("<I", 4) + b"uji\0") * 2)
        time.sleep(0.3)  # KWin baru punya mouse setelah ini

    def _find(self):
        data, found = b"", None
        while True:
            data += self.socket.recv(65536)
            while len(data) >= 8:
                target, word = struct.unpack("<II", data[:8])
                size = word >> 16
                if len(data) < size:
                    break
                body, data = data[8:size], data[size:]
                if target == REGISTRY and word & 0xFFFF == 0:
                    name, length = struct.unpack("<II", body[:8])
                    if body[8:7 + length] == b"org_kde_kwin_fake_input":
                        found = name, struct.unpack("<I", body[-4:])[0]
                if target == SYNC:
                    if not found:
                        raise RuntimeError("KWin sesi uji tidak menyediakan mouse tiruan")
                    return found

    def _send(self, target, opcode, body):
        self.socket.sendall(struct.pack("<II", target, (8 + len(body)) << 16 | opcode) + body)

    def move(self, x, y):
        self._send(INPUT, 9, struct.pack("<ii", int(x * 256), int(y * 256)))

    def click(self, x, y, button=LEFT):
        self.move(x, y)
        time.sleep(0.3)  # widget harus melihat kursor masuk dulu
        for state in (1, 0):
            self._send(INPUT, 2, struct.pack("<II", button, state))

    def close(self):
        self.socket.close()
