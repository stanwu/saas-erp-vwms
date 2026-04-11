"""Placeholder tests — functional tests to be implemented in phase 2."""

import pytest


def test_placeholder():
    """Sanity check that the test suite is wired up."""
    assert True


def test_app_importable():
    """App should import without errors."""
    from app.main import app  # noqa: F401
    assert app is not None


def test_models_importable():
    """All models should import without errors."""
    from app import models  # noqa: F401
    assert models is not None
