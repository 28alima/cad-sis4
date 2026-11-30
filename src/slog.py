"""Structured logging: one JSON object per line, same fields in every function."""
import json, os, time

LEVELS = {"DEBUG": 10, "INFO": 20, "WARN": 30, "ERROR": 40}
MIN_LEVEL = LEVELS.get(os.environ.get("LOG_LEVEL", "INFO"), 20)
SERVICE = "orders-api"


def log(level, msg, **fields):
    # level: DEBUG/INFO/WARN/ERROR; msg: short fixed text; fields: orderId, route, durationMs, errorType...
    if LEVELS[level] < MIN_LEVEL:
        return
    print(json.dumps({
        "level": level, "msg": msg, "service": SERVICE,
        "fn": os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "local"),
        "version": os.environ.get("AWS_LAMBDA_FUNCTION_VERSION", "$LATEST"),
        **fields}, default=str))


def ms_since(t0):
    return round((time.perf_counter() - t0) * 1000, 1)
