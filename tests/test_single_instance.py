import subprocess
import sys
import time
import uuid
from pathlib import Path

from frmt_cnvrtr.ui.single_instance import SingleInstance

SRC = str(Path(__file__).resolve().parent.parent / "src")


def test_second_copy_hands_files_to_first(qapp, tmp_path):
    name = f"FrmtCnvrtrTest-{uuid.uuid4().hex[:8]}"
    primary = SingleInstance(name)
    assert not primary.is_secondary
    assert primary.listen()
    received = []
    primary.files_received.connect(received.append)

    files = [str(tmp_path / "a b ü.png"), str(tmp_path / "c.pdf")]
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]);"
        "from PySide6.QtCore import QCoreApplication; app = QCoreApplication([]);"
        "from frmt_cnvrtr.ui.single_instance import SingleInstance, send_to_primary;"
        "s = SingleInstance(sys.argv[2]); assert s.is_secondary, 'mutex not shared';"
        "sys.exit(0 if send_to_primary(sys.argv[3:], name=sys.argv[2], wait_s=5) else 3)"
    )
    proc = subprocess.Popen([sys.executable, "-c", code, SRC, name, *files])
    deadline = time.monotonic() + 15
    while not received and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.02)
    assert proc.wait(10) == 0
    assert received == [files]
    primary.close()
    primary.close()  # closing twice is harmless
    qapp.processEvents()


def test_window_queues_files_received_while_busy(qapp, tmp_path):
    from fixtures.samples import make_image
    from frmt_cnvrtr.settings import Settings
    from frmt_cnvrtr.ui.main_window import MainWindow

    w = MainWindow(Settings())
    w.interactive = False
    w.receive_files([str(make_image(tmp_path / "first.png"))])
    assert [p.name for p in w.files] == ["first.png"]
    w.worker = object()  # pretend a conversion is running
    w.receive_files([str(make_image(tmp_path / "later.png"))])
    assert [p.name for p in w._pending] == ["later.png"]
    w.worker = None
    w.close()
