def parse_cookies(cookie_header: str) -> dict:
    """
    Parses a raw Cookie header string into a dictionary.
    
    Args:
        cookie_header (str): The raw Cookie header string.

    Returns:
        dict: A dictionary of cookie key-value pairs.
    """
    cookies = {}
    if not cookie_header:
        return cookies

    parts = cookie_header.split(';')
    for part in parts:
        if '=' in part:
            key, value = part.strip().split('=', 1)
            cookies[key] = value
        else:
            # Handle cookie flags like HttpOnly (rare in Cookie header, more in Set-Cookie)
            cookies[part.strip()] = True
    return cookies
