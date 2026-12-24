"""Suhu laptop di panel: sensor yang ditampilkan, batas warna, dan angka yang benar-benar datang."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "home/.local/share/plasma/plasmoids/local.chino.suhu/contents/ui"
RUNNER = Path("/usr/lib/qt6/bin/qmltestrunner")

IDS = ["cpu/all/maximumTemperature", "cpu/all/averageTemperature", "cpu/cpu0/temperature", "gpu/gpu0/temperature",
       "lmsensors/acer-isa-0ace/temp1", "lmsensors/acer-isa-0ace/temp2", "lmsensors/acer-isa-0ace/temp3",
       "lmsensors/acer-isa-0ace/fan2", "lmsensors/acer-isa-0ace/fan1", "lmsensors/nvme-pci-e200/temp1",
       "lmsensors/nvme-pci-e100/temp1", "lmsensors/nvme-pci-e100/temp2", "lmsensors/spd5118-i2c-7-50/temp1",
       "lmsensors/iwlwifi_1-virtual-0/temp1", "lmsensors/[^/]+/temp\\d+"]


@unittest.skipUnless(RUNNER.exists(), "butuh qmltestrunner")
class TemperatureTest(unittest.TestCase):
    def test_rows_levels_and_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tst_suhu.qml"
            path.write_text(f'''import QtTest
import "file://{UI}/suhu.js" as Suhu
TestCase {{ name: "Suhu"
    function test_rows() {{
        const rows = Suhu.rows({json.dumps(IDS)})
        compare(rows.map(r => r.name).join(), "CPU,GPU,RAM,SSD 1,SSD 2,WiFi,Kipas CPU,Kipas GPU")
        compare(rows[3].id, "lmsensors/nvme-pci-e100/temp1")
        verify(!rows.some(r => r.id.startsWith("gpu/")))  // akan membangunkan kartu NVIDIA
        compare(Suhu.rows([]).length, 0)
    }}
    function test_level() {{ compare([84.9, 85, 94, 95].map(v => Suhu.level(v, 85, 95)).join(), "0,1,1,2") }}
    function test_text() {{
        compare(Suhu.text(72.6, false), "73°C"); compare(Suhu.text(undefined, false), "–"); compare(Suhu.text(0, false), "–")
        compare(Suhu.text(5357, true), "5357 rpm"); compare(Suhu.text(0, true), "Mati")
    }}
}}''')
            r = subprocess.run([RUNNER, "-input", path], capture_output=True, text=True, timeout=30,
                               env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(r.returncode, 0, r.stdout[-2500:] + r.stderr[-1500:])


if __name__ == "__main__":
    unittest.main()
