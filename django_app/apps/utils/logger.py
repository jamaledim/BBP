import logging
import sys

# Define your desired log level (e.g., DEBUG, INFO, WARNING, ERROR, CRITICAL)
LOG_LEVEL = logging.INFO

# Define the log format
LOG_FORMAT = '%(asctime)s [%(levelname)s] %(name)s:%(lineno)d - %(message)s'

# Create a formatter
formatter = logging.Formatter(LOG_FORMAT)

# Create a handler (e.g., StreamHandler for console output)
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(formatter)

# Get the root logger
logger = logging.getLogger()
logger.setLevel(LOG_LEVEL)
logger.addHandler(handler)

def get_logger(name):
    """Returns a logger instance with the specified name."""
    return logging.getLogger(name)