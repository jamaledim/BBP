import logging
import sys
from pathlib import Path
from config import config

conf = config()

def setup_logger(name: str, log_file: str = None, level = conf["LOG_LEVEL"]) -> logging.Logger:
    """Sets up a logger that can be used across different modules."""
    
    logger = logging.getLogger(name)
    if logger.handlers:  # Avoid adding duplicate handlers
        return logger  

    logger.setLevel(level)
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler (if log_file is provided)
    if log_file:
        log_path = Path(log_file).resolve()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    # Prevent log messages from propagating to the root logger
    logger.propagate = False

    return logger
