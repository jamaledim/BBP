def get_platform_base_url(platform):
    platform_urls = {
        "hackerone": "https://hackerone.com",
        "bugcrowd": "https://bugcrowd.com",
        "intigriti": "https://intigriti.com",
        "yeswehack": "https://yeswehack.com/programs"
    }
    return platform_urls.get(platform.lower(), "")