"""What every pipeline command shares: logging, timing and a clear exit code."""

import time
from collections.abc import Callable

from app.core.logging import configure_logging, get_logger

from openhealth_ml import REPO_ROOT

logger = get_logger("ml")


class PipelineError(Exception):
    """A step cannot continue for a reason the person running it can act on."""


def run(main: Callable[[], None]) -> None:
    """Runs a command. Logs go to the console and, as JSON, to ``ml/logs``."""
    configure_logging(log_dir=REPO_ROOT / "ml" / "logs")
    started = time.perf_counter()
    try:
        main()
    except PipelineError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from None
    except Exception:
        logger.exception("Stopped by an unexpected error")
        raise SystemExit(1) from None
    logger.info("Finished in %.1f s", time.perf_counter() - started)
