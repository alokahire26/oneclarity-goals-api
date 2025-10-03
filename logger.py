# logger.py
import logging
import os

def get_logger(name: str) -> logging.Logger:
    """
    Creates a module-level logger with a consistent format.
    Level is controlled by LOG_LEVEL in .env
    """
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # prevent duplicate handlers in reloader
    logger.setLevel(level)

    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(
        "[%(asctime)s] %(levelname)s %(name)s: %(message)s"
    ))
    logger.addHandler(handler)
    return logger
