"""Shared fixtures for the MedRadar product tests.

The tests run against the committed snapshot in data/product/ (the same data the product
serves), so they verify the real measurement path rather than a mock. If the snapshot is
absent the data-dependent tests skip with an explicit message instead of failing.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "medradar" / "product" / "snapshot"
#: A path that never exists: tests must be independent of whatever identity-review ledger a
#: developer happens to have in data/identity/review.db. Tests that exercise the ledger pass an
#: explicit review_db.
NO_REVIEW_LEDGER = ROOT / "build" / "no-such-review-ledger.db"


@pytest.fixture(scope="session")
def dataset():
    from medradar.product.dataset import load_dataset

    if not (DATA_DIR / "snapshot.json").exists():
        pytest.skip("no committed snapshot at medradar/product/snapshot; run python scripts/product_collect.py")
    return load_dataset(DATA_DIR, review_db=NO_REVIEW_LEDGER)


@pytest.fixture(scope="session")
def client(dataset):
    """A client whose first request is not the one that pays for the dataset build.

    K-27: `create_app` starts a background thread to build the dataset, and `dataset()` answers
    **503 `dataset_warming`** while `holder.loading()` is true - correctly, because a real request must
    not wait on a cold build. But a test has no such constraint, and the test that happens to run first
    was the one told to retry: `test_events_page_size_bounds` and three others failed with `assert 503
    == 400` when run alone and passed inside the suite purely because something earlier had already
    waited out the build. The suite's exit 0 was therefore evidence of ordering, not of correctness.

    `dataset` above does not help here: it loads a Dataset for the tests to inspect, while the app has
    its own `DatasetHolder` with its own build. So wait on that holder once, here, with a deadline
    instead of forever - a hanging fixture would be a worse failure than the one being fixed.
    """
    import time

    from fastapi.testclient import TestClient

    from medradar.product.api import create_app

    app = create_app(data_dir=DATA_DIR)
    with TestClient(app) as test_client:
        holder = getattr(app.state, "holder", None)
        if holder is not None:
            deadline = time.monotonic() + 180.0
            while holder.loading() and time.monotonic() < deadline:
                time.sleep(0.02)
            # If the build did not finish, let the tests see the real 503 rather than an opaque
            # failure here - the warming path is itself worth testing.
        yield test_client
