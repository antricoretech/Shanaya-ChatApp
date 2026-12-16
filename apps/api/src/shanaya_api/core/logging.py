import json
import logging
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Allowlisted fields only; exception text and raw library messages omitted."""

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "event": record.getMessage() if record.name.startswith("shanaya_api") else "library_log",
        }
        for name in ("request_id", "method", "route", "status", "duration_ms", "exception_type"):
            value = getattr(record, name, None)
            if value is not None:
                data[name] = value
        # Internal measurements only. Never serialize arbitrary nested dictionaries.
        if record.name == 'shanaya_api.generations':
            from shanaya_api.core.telemetry import sanitized_generation_fields
            data.update(sanitized_generation_fields(record))
        return json.dumps(data)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("shanaya_api")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
