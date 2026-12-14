import os
import sys
from pathlib import Path

os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")

from bms_can.app import DEFAULT_DBC, run


if __name__ == "__main__":
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DBC
    try:
        raise SystemExit(run(db_path))
    except Exception as exc:
        from PyQt5.QtWidgets import QApplication, QMessageBox

        app = QApplication.instance() or QApplication([])
        QMessageBox.critical(None, "BMS CAN 上位机启动失败", str(exc))
        raise SystemExit(1)

