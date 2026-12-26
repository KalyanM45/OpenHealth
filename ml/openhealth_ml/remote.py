"""Takes a few files out of a large ZIP on the web without downloading all of it."""

import io
import urllib.request
import zipfile
from pathlib import Path

from app.core.logging import get_logger

from openhealth_ml.cli import PipelineError

logger = get_logger("ml.remote")

BLOCK = 4 * 1024 * 1024


class RemoteFile(io.RawIOBase):
    """A seekable file over HTTP range requests."""

    def __init__(self, url: str) -> None:
        self.url = url
        self._position = 0
        # One byte is enough to learn the size and the address behind any redirect. Some hosts refuse HEAD.
        first = urllib.request.Request(url, headers={"Range": "bytes=0-0"})  # noqa: S310 - fixed https sources
        with urllib.request.urlopen(first, timeout=30) as response:  # noqa: S310
            if response.status != 206:
                raise PipelineError(f"{url} does not allow partial downloads")
            self.url = response.geturl()
            self._size = int(response.headers["Content-Range"].split("/")[1])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        self._position = {io.SEEK_SET: 0, io.SEEK_CUR: self._position, io.SEEK_END: self._size}[whence] + offset
        return self._position

    def readinto(self, buffer: memoryview) -> int:
        if self._position >= self._size:
            return 0
        last = min(self._position + len(buffer), self._size) - 1
        request = urllib.request.Request(self.url, headers={"Range": f"bytes={self._position}-{last}"})  # noqa: S310
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            if response.status != 206:
                raise PipelineError(f"{self.url} no longer allows partial downloads")
            data = response.read()
        buffer[: len(data)] = data
        self._position += len(data)
        return len(data)


def fetch_members(url: str, members: dict[str, int], out: Path) -> None:
    """Copies the members, given with the CRC each must have, into a local ZIP."""
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_suffix(".part")
    logger.info("Fetching %d files from %s", len(members), url)
    with (
        zipfile.ZipFile(io.BufferedReader(RemoteFile(url), BLOCK)) as source,
        zipfile.ZipFile(partial, "w", zipfile.ZIP_STORED) as target,
    ):
        for name, crc in sorted(members.items(), key=lambda m: source.getinfo(m[0]).header_offset):
            if source.getinfo(name).CRC != crc:
                raise PipelineError(f"{name} in {url} changed")
            target.writestr(name, source.read(name))  # zipfile checks the CRC of what it read
    partial.replace(out)
