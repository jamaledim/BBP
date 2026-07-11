from datetime import datetime
# Convert timestamps to datetime
def parse_timestamp(dt_str):
    return datetime.fromisoformat(dt_str.replace("Z", "+00:00")) if dt_str else None

