import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import httpx
import pytest
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication


@pytest.fixture(autouse=True)
def block_unmocked_httpx_requests(monkeypatch):
    def fail_unmocked_request(
        _transport: httpx.HTTPTransport,
        request: httpx.Request,
    ) -> httpx.Response:
        raise AssertionError(
            f"Unmocked HTTP request blocked during tests: {request.method}"
        )

    monkeypatch.setattr(
        httpx.HTTPTransport,
        "handle_request",
        fail_unmocked_request,
    )


@pytest.fixture(scope="session")
def qapp():
    application = QApplication.instance() or QApplication([])
    yield application
    QThreadPool.globalInstance().waitForDone(1000)
    for widget in QApplication.topLevelWidgets():
        widget.close()
        widget.deleteLater()
    application.processEvents()
