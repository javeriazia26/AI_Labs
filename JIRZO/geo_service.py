import ipaddress
import logging

from flask import current_app

log = logging.getLogger(__name__)
_reader = None
_warned = False


def _get_reader():
    global _reader
    if _reader is None:
        import geoip2.database          
        _reader = geoip2.database.Reader(current_app.config.get("GEOIP_DB_PATH", "GeoLite2-City.mmdb"))
    return _reader


def lookup_ip(ip):
    global _warned
    if current_app.config.get("APP_ENV") == "development":
        ip = current_app.config.get("GEOIP_FAKE_IP") or ip
    
    try:
        addr = ipaddress.ip_address(ip)
        if addr.is_private or addr.is_loopback or addr.is_reserved or addr.is_link_local:
            return None, None, None
        r = _get_reader().city(str(addr))
        return ((r.country.iso_code or "").upper() or None), r.location.latitude, r.location.longitude
    except (FileNotFoundError, ImportError):
        if not _warned:
            log.warning("GeoIP database or geoip2 package missing: country and location will stay empty")
            _warned = True
    except Exception:
        log.debug("no location for %s", ip)
    return None, None, None
