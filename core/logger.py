import logging
from logging.handlers import RotatingFileHandler

from config.settings import HOME

log = logging.getLogger("datascope")
if not log.handlers:
    HOME.mkdir(exist_ok=True, parents=True)
    file = RotatingFileHandler(
        HOME / "diagnostics.log", maxBytes=1000000, backupCount=2, encoding="utf-8"
    )
    file.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(file)
    log.setLevel(logging.INFO)
    log.propagate = False
