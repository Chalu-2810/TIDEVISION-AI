import pytest

from src.data.cleaning import clean_raw
from src.data.ingestion import load_raw
from src.data.pipeline import run_pipeline


@pytest.fixture(scope="session")
def real_raw():
    return clean_raw(load_raw())[0]


@pytest.fixture(scope="session")
def pipeline():
    return run_pipeline()


@pytest.fixture(scope="session")
def bundle():
    from src.analysis_service import build_bundle

    return build_bundle()
