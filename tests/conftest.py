"""
Pytest configuration for Doomsday OS tests.
"""

import asyncio
import functools
import inspect

import pytest


def pytest_configure(config):
    """Configure custom pytest markers."""
    config.addinivalue_line(
        "markers", "kiwix: mark test as requiring a running kiwix-serve instance"
    )
    config.addinivalue_line(
        "markers", "ollama: mark test as requiring a running Ollama instance"
    )
    config.addinivalue_line(
        "markers", "asyncio: mark test as an async test to be run with asyncio"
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


def pytest_pyfunc_call(pyfuncitem):
    """Run async test functions in the event loop."""
    if inspect.iscoroutinefunction(pyfuncitem.obj):
        # Get the test function's parameter names
        sig = inspect.signature(pyfuncitem.obj)
        expected_args = set(sig.parameters.keys())
        
        # Filter funcargs to only include expected parameters
        funcargs = {k: v for k, v in pyfuncitem.funcargs.items() if k in expected_args}
        testfunction = pyfuncitem.obj
        
        # Use asyncio.run() which handles cleanup properly
        asyncio.run(testfunction(**funcargs))
        return True


@pytest.hookimpl(tryfirst=True)
def pytest_fixture_setup(fixturedef, request):
    """Handle async fixtures by wrapping them."""
    if inspect.isasyncgenfunction(fixturedef.func):
        original_func = fixturedef.func
        
        @functools.wraps(original_func)
        def wrapper(*args, **kwargs):
            # We need to manage the async generator manually
            gen = None
            loop = None
            
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                gen = original_func(*args, **kwargs)
                
                async def get_value():
                    return await gen.__anext__()
                
                result = loop.run_until_complete(get_value())
                yield result
                
                # Cleanup
                async def cleanup():
                    try:
                        await gen.__anext__()
                    except StopAsyncIteration:
                        pass
                    finally:
                        await gen.aclose()
                
                loop.run_until_complete(cleanup())
                
            except StopAsyncIteration:
                pass
            finally:
                if loop:
                    # Cancel pending tasks
                    try:
                        pending = asyncio.all_tasks(loop)
                        for task in pending:
                            task.cancel()
                        if pending:
                            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                    except Exception:
                        pass
                    finally:
                        loop.close()
                        asyncio.set_event_loop(None)
        
        fixturedef.func = wrapper
