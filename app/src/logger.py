import logging
import time
import asyncio
import contextvars
from functools import wraps
from pathlib import Path
from typing import Any, Callable

# Context variables for thread-safe/async-safe logging
michraz_ctx = contextvars.ContextVar("michraz", default="N/A")
doc_ctx = contextvars.ContextVar("doc", default="N/A")

class ContextFilter(logging.Filter):
    """Filter that injects the current michraz and doc IDs from contextvars
    into every LogRecord.
    """
    def filter(self, record: logging.LogRecord) -> bool:
        """Injects context variables into the log record.

        Args:
            record (logging.LogRecord): The log record to be filtered/modified.

        Returns:
            bool: True if the record should be logged.
        """
        record.michraz = michraz_ctx.get()
        record.doc = doc_ctx.get()
        return True

def set_log_context(michraz_id: str = "N/A", doc_id: str = "N/A") -> None:
    """Helper to quickly set both context variables for logging.

    Args:
        michraz_id (str): The ID of the current michraz. Defaults to "N/A".
        doc_id (str): The ID of the current document. Defaults to "N/A".
    """
    michraz_ctx.set(michraz_id)
    doc_ctx.set(doc_id)

def setup_logger(log_file_path: str = "logger.log") -> logging.Logger:
    """Configures and returns the project-specific logger.

    This logger includes a ContextFilter for injecting michraz and doc IDs,
    and outputs to both a file and the console.

    Args:
        log_file_path (str): Path to the log file. Defaults to "logger.log".

    Returns:
        logging.Logger: The configured logger instance.
    """
    logger = logging.getLogger("ProjectLogger")
    
    # Prevent adding handlers multiple times if setup_logger is called twice
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    
    # Common Formatter
    formatter = logging.Formatter(
        '%(asctime)s - [%(michraz)s] - [%(doc)s] - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )

    # 1. File Handler
    log_file = Path(log_file_path).absolute()
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 2. Console Handler (Crucial for Docker, local testing, and Devops)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Add the ContextFilter directly to the logger
    logger.addFilter(ContextFilter())
    
    return logger

def time_execution(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorator to log execution time of a function. Works for both sync and async."""
    if asyncio.iscoroutinefunction(func):
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            local_logger = logging.getLogger("ProjectLogger")
            start_time = time.perf_counter()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.perf_counter() - start_time
                local_logger.info(f"Async function {func.__name__} executed in {duration:.4f} seconds")
        return async_wrapper

    @wraps(func)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        local_logger = logging.getLogger("ProjectLogger")
        start_time = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            duration = time.perf_counter() - start_time
            local_logger.info(f"Function {func.__name__} executed in {duration:.4f} seconds")
    return sync_wrapper

# Initialize the logger instance for importing across the project
logger = setup_logger()