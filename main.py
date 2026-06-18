import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from ai.memory_manager import MemoryManager
from app.controller import AppController


def main() -> int:
    application = QApplication.instance() or QApplication(sys.argv)
    try:
        controller = AppController(application, MemoryManager())
    except (OSError, ValueError) as error:
        QMessageBox.critical(None, "启动失败", f"无法读取配置：{error}")
        return 1

    controller.start()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
