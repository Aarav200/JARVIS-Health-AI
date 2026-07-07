"""
Application-wide logger configuration (loguru).
"""
import sys

from loguru import logger

from app.config import get_settings

settings = get_settings()

logger.remove()
logger.add(
    sys.stdout,
    level=settings.LOG_LEVEL,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
           "<cyan>{module}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    colorize=True,
)
logger.add(
    "reports/app.log",
    level="INFO",
    rotation="5 MB",
    retention="14 days",
    enqueue=True,
)

__all__ = ["logger"]
