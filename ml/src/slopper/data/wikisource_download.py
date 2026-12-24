import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from slopper.data.constants import HASH_CHUNK_BYTES
from slopper.data.wikisource_constants import (
    APPEND_MODE,
    CHECKSUMS_URL,
    COURTESY_DELAY_SECONDS,
    DATED_DUMP_URL_TEMPLATE,
    DOWNLOAD_CHUNK_BYTES,
    DUMP_DIR,
    DUMP_FILE_PATTERN,
    DUMPS_BASE_URL,
    HTTP_PARTIAL_CONTENT,
    PARTIAL_SUFFIX,
    PROGRESS_EVERY_BYTES,
    RANGE_HEADER,
    RANGE_TEMPLATE,
    REQUEST_TIMEOUT_SECONDS,
    USER_AGENT,
    WRITE_MODE,
)

DUMP_FILE_REGEX: re.Pattern[str] = re.compile(DUMP_FILE_PATTERN, re.MULTILINE)


@dataclass(frozen=True, slots=True)
class DumpInfo:
    sha1: str
    file_name: str
    date: str
    url: str


def find_dump(checksums: str) -> DumpInfo:
    match: re.Match[str] | None = DUMP_FILE_REGEX.search(checksums)
    if match is None:
        raise ValueError(f"no pages-articles dump listed in {CHECKSUMS_URL}")
    sha1: str = match.group(1)
    file_name: str = match.group(2)
    date: str = match.group(3)
    url: str = DATED_DUMP_URL_TEMPLATE.format(base=DUMPS_BASE_URL, date=date, file_name=file_name)
    return DumpInfo(sha1=sha1, file_name=file_name, date=date, url=url)


def sha1_of_file(path: Path) -> str:
    digest: hashlib._Hash = hashlib.sha1()
    chunk: bytes
    with path.open("rb") as stream:
        while chunk := stream.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def download_with_resume(client: httpx.Client, url: str, destination: Path) -> None:
    partial: Path = destination.with_name(destination.name + PARTIAL_SUFFIX)
    already: int = 0
    headers: dict[str, str] = {}
    if partial.exists():
        already = partial.stat().st_size
        headers[RANGE_HEADER] = RANGE_TEMPLATE.format(start=already)
    with client.stream("GET", url, headers=headers) as response:
        response.raise_for_status()
        mode: str = WRITE_MODE
        if response.status_code == HTTP_PARTIAL_CONTENT:
            mode = APPEND_MODE
        else:
            already = 0
        written: int = already
        next_report: int = written + PROGRESS_EVERY_BYTES
        chunk: bytes
        with partial.open(mode) as stream:
            for chunk in response.iter_bytes(DOWNLOAD_CHUNK_BYTES):
                stream.write(chunk)
                written += len(chunk)
                if written >= next_report:
                    print(f"downloaded: {written >> 20} MB", flush=True)
                    next_report += PROGRESS_EVERY_BYTES
    partial.replace(destination)


def run() -> None:
    DUMP_DIR.mkdir(parents=True, exist_ok=True)
    headers: dict[str, str] = {"User-Agent": USER_AGENT}
    with httpx.Client(headers=headers, timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=True) as client:
        checksums: httpx.Response = client.get(CHECKSUMS_URL)
        checksums.raise_for_status()
        dump: DumpInfo = find_dump(checksums.text)
        destination: Path = DUMP_DIR / dump.file_name
        print(f"user agent: {USER_AGENT}")
        print(f"dump: {dump.url}")
        if destination.exists() and sha1_of_file(destination) == dump.sha1:
            print("already downloaded and verified")
            return
        time.sleep(COURTESY_DELAY_SECONDS)
        download_with_resume(client, dump.url, destination)
    actual: str = sha1_of_file(destination)
    if actual != dump.sha1:
        destination.unlink()
        raise ValueError(f"SHA-1 mismatch for {dump.file_name}: expected {dump.sha1}, got {actual}; file removed")
    print(f"verified SHA-1 {actual}: {destination}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
