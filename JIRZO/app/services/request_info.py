from flask import has_request_context, request


def client_ip():
    if has_request_context() and request.remote_addr:
        return request.remote_addr
    return "unknown"      # scripts, tests, background jobs: no request exists