import json
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from slopper.data.wikisource_constants import (
    AUTHOR_QUERY_TEMPLATE,
    COURTESY_DELAY_SECONDS,
    DEFAULT_RETRY_AFTER_SECONDS,
    HTTP_TOO_MANY_REQUESTS,
    INDEX_PATH,
    NS_AUTHOR,
    REQUEST_TIMEOUT_SECONDS,
    RETRY_AFTER_HEADER,
    SPARQL_LANGUAGE_TAG,
    USER_AGENT,
    WIKIDATA_ACCEPT,
    WIKIDATA_BATCH_FILE_TEMPLATE,
    WIKIDATA_BATCH_SIZE,
    WIKIDATA_DIR,
    WIKIDATA_ITEM_URL_PREFIX,
    WIKIDATA_SPARQL_URL,
    WIKIDATA_YEAR_PATTERN,
    WIKISOURCE_SITE_IRI,
)

WIKIDATA_YEAR_REGEX: re.Pattern[str] = re.compile(WIKIDATA_YEAR_PATTERN)

AUTHORS_SCHEMA_SQL: str = """
DROP TABLE IF EXISTS authors;
CREATE TABLE authors (
    title        TEXT PRIMARY KEY,
    qid          TEXT,
    death_year   INTEGER,
    birth_year   INTEGER,
    floruit_year INTEGER
) STRICT;
"""
INSERT_AUTHOR_SQL: str = (
    "INSERT INTO authors (title, qid, death_year, birth_year, floruit_year) VALUES (?, ?, ?, ?, ?)"
)


@dataclass(slots=True)
class AuthorDates:
    qid: str
    death_year: int | None = None
    birth_year: int | None = None
    floruit_year: int | None = None


def sparql_literal(value: str) -> str:
    escaped: str = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"@{SPARQL_LANGUAGE_TAG}'


def build_query(titles: list[str]) -> str:
    names: str = " ".join(sparql_literal(title) for title in titles)
    return AUTHOR_QUERY_TEMPLATE.format(names=names, site=WIKISOURCE_SITE_IRI)


def year_of(binding: dict[str, Any], key: str) -> int | None:
    cell: dict[str, str] | None = binding.get(key)
    if cell is None:
        return None
    match: re.Match[str] | None = WIKIDATA_YEAR_REGEX.match(cell.get("value", ""))
    if match is None:
        return None
    year: int = int(match.group(2))
    if match.group(1):
        return -year
    return year


def latest(current: int | None, candidate: int | None) -> int | None:
    if candidate is None:
        return current
    if current is None:
        return candidate
    return max(current, candidate)


def fetch_batch(client: httpx.Client, titles: list[str]) -> dict[str, Any]:
    response: httpx.Response = client.post(WIKIDATA_SPARQL_URL, data={"query": build_query(titles)})
    if response.status_code == HTTP_TOO_MANY_REQUESTS:
        wait: float = float(response.headers.get(RETRY_AFTER_HEADER, DEFAULT_RETRY_AFTER_SECONDS))
        print(f"server asked to slow down: waiting {wait} s", flush=True)
        time.sleep(wait)
        response = client.post(WIKIDATA_SPARQL_URL, data={"query": build_query(titles)})
    response.raise_for_status()
    return response.json()


def load_or_fetch(client: httpx.Client, index: int, titles: list[str]) -> dict[str, Any]:
    path: Path = WIKIDATA_DIR / WIKIDATA_BATCH_FILE_TEMPLATE.format(index=index)
    if path.exists():
        return json.loads(path.read_text())
    result: dict[str, Any] = fetch_batch(client, titles)
    path.write_text(json.dumps(result, ensure_ascii=False))
    time.sleep(COURTESY_DELAY_SECONDS)
    return result


def merge_bindings(result: dict[str, Any], authors: dict[str, AuthorDates]) -> None:
    binding: dict[str, Any]
    for binding in result["results"]["bindings"]:
        title: str = binding["name"]["value"]
        qid: str = binding["item"]["value"].removeprefix(WIKIDATA_ITEM_URL_PREFIX)
        dates: AuthorDates = authors.setdefault(title, AuthorDates(qid=qid))
        dates.death_year = latest(dates.death_year, year_of(binding, "death"))
        dates.birth_year = latest(dates.birth_year, year_of(binding, "birth"))
        dates.floruit_year = latest(dates.floruit_year, year_of(binding, "floruit"))


def run() -> None:
    WIKIDATA_DIR.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = sqlite3.connect(INDEX_PATH)
    titles: list[str] = [
        title for (title,) in connection.execute(
            "SELECT title FROM pages WHERE namespace = ? ORDER BY title", (NS_AUTHOR,)
        ).fetchall()
    ]
    batches: list[list[str]] = [
        titles[start : start + WIKIDATA_BATCH_SIZE] for start in range(0, len(titles), WIKIDATA_BATCH_SIZE)
    ]
    print(f"author pages: {len(titles)} | batches: {len(batches)} | user agent: {USER_AGENT}", flush=True)
    authors: dict[str, AuthorDates] = {}
    headers: dict[str, str] = {"User-Agent": USER_AGENT, "Accept": WIKIDATA_ACCEPT}
    index: int
    batch: list[str]
    with httpx.Client(headers=headers, timeout=REQUEST_TIMEOUT_SECONDS) as client:
        for index, batch in enumerate(batches):
            merge_bindings(load_or_fetch(client, index, batch), authors)
            print(f"batch {index + 1}/{len(batches)} | matched so far: {len(authors)}", flush=True)
    rows: list[tuple[str, str, int | None, int | None, int | None]] = [
        (title, dates.qid, dates.death_year, dates.birth_year, dates.floruit_year)
        for title, dates in authors.items()
    ]
    with connection:
        connection.executescript(AUTHORS_SCHEMA_SQL)
        connection.executemany(INSERT_AUTHOR_SQL, rows)
    with_death: int = sum(1 for row in rows if row[2] is not None)
    connection.close()
    print(f"matched on Wikidata: {len(rows)}/{len(titles)} | with death year: {with_death}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
