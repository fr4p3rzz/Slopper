import bz2
import re
import sqlite3
from pathlib import Path
from xml.etree.ElementTree import Element, iterparse

from slopper.data.wikisource_constants import (
    DUMP_DIR,
    INDEX_PATH,
    INDEXED_NAMESPACES,
    INSERT_BATCH_ROWS,
    MAIN_QUALITY_PATTERN,
    NS_MAIN,
    NS_PAGE,
    PAGE_QUALITY_PATTERN,
    PROGRESS_EVERY_PAGES,
    XML_END_EVENT,
    XML_NAMESPACE_SEPARATOR,
    XML_PAGE_TAG,
)

MAIN_QUALITY_REGEX: re.Pattern[str] = re.compile(MAIN_QUALITY_PATTERN)
PAGE_QUALITY_REGEX: re.Pattern[str] = re.compile(PAGE_QUALITY_PATTERN)

INDEX_SCHEMA_SQL: str = """
DROP TABLE IF EXISTS pages;
CREATE TABLE pages (
    namespace INTEGER NOT NULL,
    title     TEXT NOT NULL,
    quality   INTEGER,
    text      TEXT NOT NULL,
    PRIMARY KEY (namespace, title)
) STRICT, WITHOUT ROWID;
"""
INSERT_PAGE_SQL: str = "INSERT OR REPLACE INTO pages (namespace, title, quality, text) VALUES (?, ?, ?, ?)"


def local_tag(element: Element) -> str:
    return element.tag.rsplit(XML_NAMESPACE_SEPARATOR, 1)[-1]


def child_text(page: Element, name: str) -> str | None:
    child: Element | None = page.find(f".//{{*}}{name}")
    if child is None:
        return None
    return child.text


def quality_of(namespace: int, text: str) -> int | None:
    regex: re.Pattern[str] | None = None
    if namespace == NS_MAIN:
        regex = MAIN_QUALITY_REGEX
    if namespace == NS_PAGE:
        regex = PAGE_QUALITY_REGEX
    if regex is None:
        return None
    match: re.Match[str] | None = regex.search(text)
    if match is None:
        return None
    return int(match.group(1))


def find_dump() -> Path:
    dumps: list[Path] = sorted(DUMP_DIR.glob("itwikisource-*-pages-articles.xml.bz2"))
    if not dumps:
        raise FileNotFoundError(f"no dump in {DUMP_DIR}: run slopper.data.wikisource_download first")
    return dumps[-1]


def page_row(page: Element) -> tuple[int, str, int | None, str] | None:
    if page.find("{*}redirect") is not None:
        return None
    namespace: int = int(child_text(page, "ns") or "-1")
    if namespace not in INDEXED_NAMESPACES:
        return None
    title: str = child_text(page, "title") or ""
    text: str = child_text(page, "text") or ""
    return namespace, title, quality_of(namespace, text), text


def run() -> None:
    dump: Path = find_dump()
    connection: sqlite3.Connection = sqlite3.connect(INDEX_PATH)
    connection.executescript(INDEX_SCHEMA_SQL)
    batch: list[tuple[int, str, int | None, str]] = []
    seen: int = 0
    stored: int = 0
    event: str
    element: Element
    with bz2.open(dump, "rb") as stream:
        for event, element in iterparse(stream, events=(XML_END_EVENT,)):
            if local_tag(element) != XML_PAGE_TAG:
                continue
            seen += 1
            row: tuple[int, str, int | None, str] | None = page_row(element)
            element.clear()
            if seen % PROGRESS_EVERY_PAGES == 0:
                print(f"pages: {seen} | stored: {stored}", flush=True)
            if row is None:
                continue
            batch.append(row)
            stored += 1
            if len(batch) >= INSERT_BATCH_ROWS:
                with connection:
                    connection.executemany(INSERT_PAGE_SQL, batch)
                batch.clear()
    with connection:
        connection.executemany(INSERT_PAGE_SQL, batch)
    counts: list[tuple[int, int]] = connection.execute(
        "SELECT namespace, COUNT(*) FROM pages GROUP BY namespace ORDER BY namespace"
    ).fetchall()
    connection.close()
    print(f"dump: {dump.name} | pages seen: {seen} | stored: {stored} | by namespace: {dict(counts)}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
