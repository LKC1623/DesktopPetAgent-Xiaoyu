import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from ai.memory_manager import MemoryManager
from app.main_window import MainWindow


def main() -> int:
    application = QApplication.instance() or QApplication(sys.argv)
    try:
        window = MainWindow(MemoryManager())
    except (OSError, ValueError) as error:
        QMessageBox.critical(None, "启动失败", f"无法读取配置：{error}")
        return 1

    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
