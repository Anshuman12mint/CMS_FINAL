from __future__ import annotations

import logging

from APP.Utils.Config.AppConfig import getSettings


LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def configureLogging(force: bool = False) -> None:
    settings = getSettings()
    logging.basicConfig(
        level=getattr(logging, settings.logLevel.upper(), logging.INFO),
        format=LOG_FORMAT,
        force=force,
    )
    logging.captureWarnings(True)

