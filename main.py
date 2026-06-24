import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from ai.agent_planner_config import load_agent_planner_config
from ai.llm_config import load_llm_config
from ai.memory_manager import MemoryManager
from app.controller import AppController
from config import PROJECT_ROOT


PROJECT_ENV_PATH = PROJECT_ROOT / ".env"


def main() -> int:
    application = QApplication.instance() or QApplication(sys.argv)
    try:
        llm_config = load_llm_config(env_path=PROJECT_ENV_PATH)
        agent_planner_config = load_agent_planner_config(env_path=PROJECT_ENV_PATH)
        controller = AppController(
            application,
            MemoryManager(),
            llm_config=llm_config,
            agent_planner_config=agent_planner_config,
        )
    except (OSError, ValueError) as error:
        QMessageBox.critical(None, "启动失败", f"无法读取配置：{error}")
        return 1

    controller.start()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
