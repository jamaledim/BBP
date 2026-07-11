import os


def config():
    """
    Load the configuration settings from environment variables or default values.
    Returns a dictionary containing all the necessary configuration values.
    """
    return {
        "WATCH_DIR": os.getenv("WATCH_DIR", "/opt/bbpanel_watch/"),
        "DB_NAME": os.getenv("DB_NAME", "watch"),
        "DB_HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "DB_PORT": int(os.getenv("DB_PORT", 27017)),
        "DB_USERNAME": os.getenv("DB_USERNAME", None),
        "DB_PASSWORD": os.getenv("DB_PASSWORD", None),
        "WEBHOOK_URL": os.getenv("WEBHOOK_URL", "https://example.com/webhook"),
        "SECRET_KEY": os.getenv("SECRET_KEY", "supersecretkey"),
    }

