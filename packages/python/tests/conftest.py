"""Shared by all tests. They import the installed package, or the one in this folder with PYTHONPATH=packages/python."""

import socket
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"


@pytest.fixture
def pdfs() -> Path:
    return FIXTURES / "pdf"


@pytest.fixture
def sample_pdf(pdfs) -> Path:
    return pdfs / "sample.pdf"


@pytest.fixture
def never_answers(pdfs):
    """Options and a scan with which a parse never ends: the OCR server takes the request and says nothing."""
    with socket.create_server(("127.0.0.1", 0)) as server:
        yield {"ocr_server_url": address(server), "quiet": True}, pdfs / "receipt_scan.pdf"


def address(server) -> str:
    return f"http://127.0.0.1:{server.getsockname()[1]}"
