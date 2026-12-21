"""Keeps private links out of the access log without turning the log off."""
import logging
import re

# /sponsorships/manage/<secret> and anything after it (for example /rating) keep their shape, never the secret.
_SECRET_PATH = re.compile(r"(/sponsorships/manage/)[^/?\s\"]+")


def mask_secret_paths(text: str) -> str:
    return _SECRET_PATH.sub(r"\1[hidden]", text)


class MaskSecretPaths(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(mask_secret_paths(a) if isinstance(a, str) else a for a in record.args)
        if isinstance(record.msg, str):
            record.msg = mask_secret_paths(record.msg)
        return True


def install() -> None:
    for name in ("uvicorn.access", "uvicorn.error", "uvicorn"):
        logger = logging.getLogger(name)
        if not any(isinstance(f, MaskSecretPaths) for f in logger.filters):
            logger.addFilter(MaskSecretPaths())
