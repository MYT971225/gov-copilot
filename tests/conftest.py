"""Provide an isolated writable pytest base directory for every test run."""

import os
from pathlib import Path
import shutil
import uuid

import pytest


_dynamic_basetemp: Path | None = None


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Avoid reusing a temp directory created by another Windows identity."""
    global _dynamic_basetemp
    if config.option.basetemp is not None:
        return

    run_id = f"{os.getpid()}_{uuid.uuid4().hex[:8]}"
    _dynamic_basetemp = Path.cwd() / "tests" / f".pytest_tmp_{run_id}"
    config.option.basetemp = _dynamic_basetemp


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish() -> None:
    """Remove only the unique directory created by the current test run."""
    if _dynamic_basetemp is not None:
        shutil.rmtree(_dynamic_basetemp, ignore_errors=True)
