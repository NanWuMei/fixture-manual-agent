import contextvars
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] [trace_id=%(trace_id)s] %(message)s",
)

trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")


class _TraceFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = trace_id_var.get()
        return True


logger = logging.getLogger("fixture-manual")
logger.addFilter(_TraceFilter())
logging.getLogger().addFilter(_TraceFilter())
