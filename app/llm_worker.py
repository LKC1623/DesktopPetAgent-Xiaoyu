from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, Signal

from ai.llm_client import BaseLLMClient, LLMMessage


class LLMWorkerSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class LLMRequestTask(QRunnable):
    """Run one synchronous LLM client call outside the GUI thread."""

    def __init__(
        self,
        client: BaseLLMClient,
        messages: list[LLMMessage],
    ) -> None:
        super().__init__()
        self.client = client
        self.messages = messages
        self.signals = LLMWorkerSignals()

    def run(self) -> None:
        try:
            response = self.client.generate_reply(self.messages)
        except Exception as error:
            self.signals.failed.emit(str(error))
            return
        self.signals.succeeded.emit(response)
