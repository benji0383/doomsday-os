"""
Pytest configuration for Doomsday OS tests.
"""

import pytest


def pytest_configure(config):
    """Configure custom pytest markers."""
    config.addinivalue_line(
        "markers", "kiwix: mark test as requiring a running kiwix-serve instance"
    )
    config.addinivalue_line(
        "markers", "ollama: mark test as requiring a running Ollama instance"
    )


def pytest_addoption(parser):
    """Add command line options for integration tests."""
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help="Run integration tests that require external services",
    )


def pytest_collection_modifyitems(config, items):
    """Skip integration tests unless explicitly requested."""
    if config.getoption("--run-integration"):
        # Run all tests
        return
    
    skip_kiwix = pytest.mark.skip(reason="need --run-integration option to run")
    skip_ollama = pytest.mark.skip(reason="need --run-integration option to run")
    
    for item in items:
        if "kiwix" in item.keywords:
            item.add_marker(skip_kiwix)
        if "ollama" in item.keywords:
            item.add_marker(skip_ollama)
