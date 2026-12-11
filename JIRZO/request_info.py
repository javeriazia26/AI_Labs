from flask import app, has_request_context, request

import ipaddress

def client_ip():
    if has_request_context() and request.remote_addr:
        return request.remote_addr
    return "unknown"      # scripts, tests, background jobs: no request exists


def is_private_ip(ip):
    try:
        addr = ipaddress.ip_address(ip)
        return addr.is_private or addr.is_loopback
    except ValueError:      # "unknown" or malformed
        return True
    

def _float_header(name):
    try:
        return float(request.headers.get(name))
    except (TypeError, ValueError):
        return None


def client_location():
    """(country, lat, lon) from Vercel's headers. All None when not on Vercel."""
    if not has_request_context():
        return None, None, None
    country = request.headers.get("x-vercel-ip-country")
    return (
        country.upper() if country else None,
        _float_header("x-vercel-ip-latitude"),
        _float_header("x-vercel-ip-longitude"),
    )
    
    