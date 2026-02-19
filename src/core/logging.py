from __future__ import annotations

import sys

from loguru import logger

from src.core.config import settings


def setup_logging() -> None:
    logger.remove()

    fmt = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )

    if settings.is_production:
        logger.add(
            sys.stdout,
            format="{message}",
            level=settings.log_level,
            serialize=True,
        )
    else:
        logger.add(
            sys.stdout,
            format=fmt,
            level=settings.log_level,
            colorize=True,
        )

    logger.add(
        "logs/app_{time:YYYY-MM-DD}.log",
        rotation="50 MB",
        retention="30 days",
        compression="gz",
        level="DEBUG",
        serialize=True,
    )
