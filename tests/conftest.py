import os
from tempfile import TemporaryDirectory

_home = TemporaryDirectory()
os.environ["DATASCOPE_HOME"] = _home.name


def pytest_sessionfinish(session, exitstatus):
    import logging

    for handler in list(logging.getLogger("datascope").handlers):
        handler.close()
        logging.getLogger("datascope").removeHandler(handler)
