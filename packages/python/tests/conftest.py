"""Shared by all tests. They import the installed package, or the one in this folder with PYTHONPATH=packages/python."""

import socket
import subprocess
import sys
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


def processes_of_mac():
    """The parent, state (such as "Z" for one that has ended) and name of each process, by its number. macOS has no /proc."""
    lines = subprocess.check_output(["/bin/ps", "-axo", "pid=,ppid=,state=,comm="], text=True).splitlines()
    return {pid: (parent, state[0], Path(name).name) for pid, parent, state, name in (x.split(None, 3) for x in lines)}
