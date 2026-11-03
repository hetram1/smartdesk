import os

import pytest

os.environ.setdefault("SMARTDESK_OFFLINE", "1")


@pytest.fixture(scope="session")
def pipeline():
    from src.pipeline import SupportPipeline

    return SupportPipeline.load()
