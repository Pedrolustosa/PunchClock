def is_safe_link(link: str) -> bool:
    return link.startswith("/") and not link.startswith("//") and "://" not in link
