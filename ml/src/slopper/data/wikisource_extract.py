import hashlib
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from slopper.data.constants import EU_COPYRIGHT_TERM_YEARS, KIND_TEXT, LANG_IT, LICENSE_CC_BY_SA, TEXT_ENCODING
from slopper.data.manifest import ManifestRecord, insert_record, is_public_domain_in_eu, open_manifest
from slopper.data.wikisource_constants import (
    ANONYMOUS_NAMES,
    ATTR_FROM,
    ATTR_FROM_SECTION,
    ATTR_INDEX,
    ATTR_ONLY_SECTION,
    ATTR_TO,
    ATTR_TO_SECTION,
    AUTHOR_PAGE_PREFIX,
    CENTURY_PATTERN,
    DUMP_DIR,
    FIELD_AUTHOR,
    FIELD_EDITOR,
    FIELD_ISSUER,
    FIELD_TRANSLATOR,
    FIELD_YEAR,
    HEADER_TEMPLATE_PATTERN,
    INCLUDED_HEADER_PATTERN,
    INDEX_FIELD_AUTHOR,
    INDEX_FIELD_EDITOR,
    INDEX_FIELD_TRANSLATOR,
    INDEX_FIELD_YEAR,
    INDEX_HEADER_PATTERN,
    INDEX_PAGE_PREFIX,
    INDEX_PATH,
    INLINE_TEMPLATE_PATTERN,
    LICENSE_URL,
    MAX_HUMAN_LIFESPAN_YEARS,
    MAX_MISSING_PAGE_RATIO,
    MIN_PAGE_QUALITY_LEVEL,
    MIN_QUALITY_PERCENT,
    NOINCLUDE_PATTERN,
    NS_INDEX,
    NS_MAIN,
    NS_PAGE,
    PAGE_PAGE_PREFIX,
    PAGE_SEPARATOR,
    TITLE_SEPARATOR,
    PAGE_URL_TEMPLATE,
    PAGES_TAG_PATTERN,
    PERSON_SEPARATOR,
    PROGRESS_EVERY_TEXTS,
    REASON_ANONYMOUS_TOO_RECENT,
    REASON_INCOMPLETE_TRANSCLUSION,
    REASON_MISSING_METADATA,
    REASON_MODERN_EDITION,
    REASON_OFFICIAL_DOCUMENT,
    REASON_PROTECTED_PERSON,
    REASON_SEPARATOR,
    REASON_UNVERIFIED_PERSON,
    REASON_VARIOUS_AUTHORS,
    SECTION_BEGIN_TEMPLATE,
    SECTION_END_TEMPLATE,
    SOURCE_NAME,
    TAG_ATTRIBUTE_PATTERN,
    TEMPLATE_FIELD_PATTERN,
    TEXT_FILE_TEMPLATE,
    TEXTS_DIR,
    VARIOUS_NAMES,
    WIKILINK_PATTERN,
    YEAR_PATTERN,
)
from slopper.paths import ARTIFACTS_DIR

HEADER_TEMPLATE_REGEX: re.Pattern[str] = re.compile(HEADER_TEMPLATE_PATTERN, re.DOTALL)
INCLUDED_HEADER_REGEX: re.Pattern[str] = re.compile(INCLUDED_HEADER_PATTERN)
INDEX_HEADER_REGEX: re.Pattern[str] = re.compile(INDEX_HEADER_PATTERN, re.DOTALL)
TEMPLATE_FIELD_REGEX: re.Pattern[str] = re.compile(TEMPLATE_FIELD_PATTERN, re.MULTILINE)
PAGES_TAG_REGEX: re.Pattern[str] = re.compile(PAGES_TAG_PATTERN)
TAG_ATTRIBUTE_REGEX: re.Pattern[str] = re.compile(TAG_ATTRIBUTE_PATTERN)
NOINCLUDE_REGEX: re.Pattern[str] = re.compile(NOINCLUDE_PATTERN)
WIKILINK_REGEX: re.Pattern[str] = re.compile(WIKILINK_PATTERN)
INLINE_TEMPLATE_REGEX: re.Pattern[str] = re.compile(INLINE_TEMPLATE_PATTERN)
YEAR_REGEX: re.Pattern[str] = re.compile(YEAR_PATTERN)
CENTURY_REGEX: re.Pattern[str] = re.compile(CENTURY_PATTERN)
ROMAN_VALUES: dict[str, int] = {"I": 1, "V": 5, "X": 10, "L": 50}
CENTURY_YEARS: int = 100

PAGE_SQL: str = "SELECT quality, text FROM pages WHERE namespace = ? AND title = ?"
AUTHORS_SQL: str = "SELECT title, death_year, birth_year, floruit_year FROM authors"
MAIN_TEXTS_SQL: str = "SELECT title, quality, text FROM pages WHERE namespace = ? ORDER BY title"
KNOWN_URLS_SQL: str = "SELECT source_url FROM files WHERE source = ?"


@dataclass(frozen=True, slots=True)
class PersonDates:
    death_year: int | None
    birth_year: int | None
    floruit_year: int | None


@dataclass(slots=True)
class TextMetadata:
    authors: list[str] = field(default_factory=list)
    translators: list[str] = field(default_factory=list)
    editors: list[str] = field(default_factory=list)
    year: int | None = None
    edition_year: int | None = None
    has_issuer: bool = False
    found: bool = False


@dataclass(frozen=True, slots=True)
class Reconstruction:
    text: str
    missing_ratio: float


@dataclass(frozen=True, slots=True)
class Verdict:
    reason: str | None
    latest_death_year: int | None


def roman_to_int(roman: str) -> int:
    total: int = 0
    previous: int = 0
    letter: str
    for letter in reversed(roman):
        value: int = ROMAN_VALUES[letter]
        if value < previous:
            total -= value
        else:
            total += value
            previous = value
    return total


def parse_year(value: str) -> int | None:
    years: list[int] = [int(year) for year in YEAR_REGEX.findall(value)]
    years += [roman_to_int(century) * CENTURY_YEARS for century in CENTURY_REGEX.findall(value)]
    if not years:
        return None
    return max(years)


def clean_name(raw: str) -> str:
    without_links: str = WIKILINK_REGEX.sub(r"\1", raw)
    return INLINE_TEMPLATE_REGEX.sub("", without_links).strip()


def split_persons(value: str) -> list[str]:
    return [name for name in (clean_name(part) for part in value.split(PERSON_SEPARATOR)) if name]


def template_fields(block: str) -> dict[str, str]:
    return {key.strip(): value for key, value in TEMPLATE_FIELD_REGEX.findall(block)}


def tag_attributes(raw: str) -> dict[str, str]:
    return {name.lower(): first or second or third for name, first, second, third in TAG_ATTRIBUTE_REGEX.findall(raw)}


def first_index_name(text: str) -> str | None:
    match: re.Match[str] | None = PAGES_TAG_REGEX.search(text)
    if match is None:
        return None
    return tag_attributes(match.group(1)).get(ATTR_INDEX)


def index_fields(index: sqlite3.Connection, index_name: str | None) -> dict[str, str]:
    if index_name is None:
        return {}
    row: tuple[int | None, str] | None = index.execute(PAGE_SQL, (NS_INDEX, INDEX_PAGE_PREFIX + index_name)).fetchone()
    if row is None:
        return {}
    match: re.Match[str] | None = INDEX_HEADER_REGEX.search(row[1])
    if match is None:
        return {}
    return template_fields(match.group(1))


def page_text(index: sqlite3.Connection, namespace: int, title: str) -> str | None:
    row: tuple[int | None, str] | None = index.execute(PAGE_SQL, (namespace, title)).fetchone()
    if row is None:
        return None
    return row[1]


def ancestors_of(title: str) -> list[str]:
    parts: list[str] = title.split(TITLE_SEPARATOR)
    return [TITLE_SEPARATOR.join(parts[:length]) for length in range(len(parts) - 1, 0, -1)]


def metadata_from_header(header: re.Match[str], edition_year: int | None) -> TextMetadata:
    fields: dict[str, str] = template_fields(header.group(1))
    return TextMetadata(
        authors=split_persons(fields.get(FIELD_AUTHOR, "")),
        translators=split_persons(fields.get(FIELD_TRANSLATOR, "")),
        editors=split_persons(fields.get(FIELD_EDITOR, "")),
        year=parse_year(fields.get(FIELD_YEAR, "")),
        edition_year=edition_year,
        has_issuer=bool(fields.get(FIELD_ISSUER, "").strip()),
        found=True,
    )


def metadata_from_index(from_index: dict[str, str]) -> TextMetadata:
    edition_year: int | None = parse_year(from_index.get(INDEX_FIELD_YEAR, ""))
    return TextMetadata(
        authors=split_persons(from_index.get(INDEX_FIELD_AUTHOR, "")),
        translators=split_persons(from_index.get(INDEX_FIELD_TRANSLATOR, "")),
        editors=split_persons(from_index.get(INDEX_FIELD_EDITOR, "")),
        year=edition_year,
        edition_year=edition_year,
        found=True,
    )


def own_metadata(index: sqlite3.Connection, text: str) -> TextMetadata | None:
    from_index: dict[str, str] = index_fields(index, first_index_name(text))
    edition_year: int | None = parse_year(from_index.get(INDEX_FIELD_YEAR, ""))
    header: re.Match[str] | None = HEADER_TEMPLATE_REGEX.search(text)
    if header is not None:
        return metadata_from_header(header, edition_year)
    if INCLUDED_HEADER_REGEX.search(text) is not None and from_index:
        return metadata_from_index(from_index)
    return None


def metadata_of(index: sqlite3.Connection, title: str, text: str) -> TextMetadata:
    found: TextMetadata | None = own_metadata(index, text)
    if found is not None:
        return found
    if INCLUDED_HEADER_REGEX.search(text) is None:
        return TextMetadata()
    ancestor: str
    for ancestor in ancestors_of(title):
        ancestor_text: str | None = page_text(index, NS_MAIN, ancestor)
        if ancestor_text is None:
            continue
        found = own_metadata(index, ancestor_text)
        if found is not None:
            return found
    return TextMetadata()


def certainly_dead_before(current_year: int) -> int:
    return current_year - EU_COPYRIGHT_TERM_YEARS - MAX_HUMAN_LIFESPAN_YEARS


def person_reason(name: str, authors: dict[str, PersonDates], current_year: int) -> str | None:
    dates: PersonDates | None = authors.get(AUTHOR_PAGE_PREFIX + name)
    if dates is None:
        return f"{REASON_UNVERIFIED_PERSON}{REASON_SEPARATOR}{name}"
    if dates.death_year is not None:
        if is_public_domain_in_eu(dates.death_year, current_year):
            return None
        return f"{REASON_PROTECTED_PERSON}{REASON_SEPARATOR}{name}"
    threshold: int = certainly_dead_before(current_year)
    if dates.birth_year is not None and dates.birth_year < threshold:
        return None
    if dates.floruit_year is not None and dates.floruit_year < threshold:
        return None
    return f"{REASON_UNVERIFIED_PERSON}{REASON_SEPARATOR}{name}"


def contributor_reason(name: str, metadata: TextMetadata, authors: dict[str, PersonDates], current_year: int) -> str | None:
    lowered: str = name.lower()
    published_long_ago: bool = metadata.year is not None and metadata.year < certainly_dead_before(current_year)
    if lowered in ANONYMOUS_NAMES:
        if metadata.year is not None and is_public_domain_in_eu(metadata.year, current_year):
            return None
        return REASON_ANONYMOUS_TOO_RECENT
    if lowered in VARIOUS_NAMES:
        if published_long_ago:
            return None
        return REASON_VARIOUS_AUTHORS
    reason: str | None = person_reason(name, authors, current_year)
    if reason is not None and reason.startswith(REASON_UNVERIFIED_PERSON) and published_long_ago:
        return None
    return reason


def latest_death(names: list[str], authors: dict[str, PersonDates]) -> int | None:
    deaths: list[int] = [
        dates.death_year
        for dates in (authors.get(AUTHOR_PAGE_PREFIX + name) for name in names)
        if dates is not None and dates.death_year is not None
    ]
    if not deaths:
        return None
    return max(deaths)


def judge(metadata: TextMetadata, authors: dict[str, PersonDates], current_year: int) -> Verdict:
    everyone: list[str] = metadata.authors + metadata.translators + metadata.editors
    death: int | None = latest_death(everyone, authors)
    if not metadata.found:
        return Verdict(REASON_MISSING_METADATA, death)
    if not metadata.authors and metadata.has_issuer:
        return Verdict(REASON_OFFICIAL_DOCUMENT, death)
    if not metadata.authors:
        return Verdict(REASON_MISSING_METADATA, death)
    if metadata.edition_year is not None and not is_public_domain_in_eu(metadata.edition_year, current_year):
        return Verdict(f"{REASON_MODERN_EDITION}{REASON_SEPARATOR}{metadata.edition_year}", death)
    name: str
    for name in everyone:
        reason: str | None = contributor_reason(name, metadata, authors, current_year)
        if reason is not None:
            return Verdict(reason, death)
    return Verdict(None, death)


def section_slice(content: str, begin: str | None, end: str | None) -> str:
    sliced: str = content
    if begin is not None:
        start: re.Match[str] | None = re.search(SECTION_BEGIN_TEMPLATE.format(name=re.escape(begin)), sliced)
        if start is not None:
            sliced = sliced[start.end() :]
    if end is not None:
        stop: re.Match[str] | None = re.search(SECTION_END_TEMPLATE.format(name=re.escape(end)), sliced)
        if stop is not None:
            sliced = sliced[: stop.start()]
    return sliced


def expand_pages_tag(index: sqlite3.Connection, raw_attributes: str, counters: Counter[str]) -> str:
    attributes: dict[str, str] = tag_attributes(raw_attributes)
    index_name: str | None = attributes.get(ATTR_INDEX)
    first: str = attributes.get(ATTR_FROM, "")
    last: str = attributes.get(ATTR_TO, first)
    if index_name is None or not first.isdigit() or not last.isdigit():
        counters["missing"] += 1
        counters["total"] += 1
        return ""
    numbers: list[int] = list(range(int(first), int(last) + 1))
    only: str | None = attributes.get(ATTR_ONLY_SECTION)
    parts: list[str] = []
    position: int
    number: int
    for position, number in enumerate(numbers):
        counters["total"] += 1
        row: tuple[int | None, str] | None = index.execute(
            PAGE_SQL, (NS_PAGE, f"{PAGE_PAGE_PREFIX}{index_name}/{number}")
        ).fetchone()
        if row is None or row[0] is None or row[0] < MIN_PAGE_QUALITY_LEVEL:
            counters["missing"] += 1
            continue
        content: str = NOINCLUDE_REGEX.sub("", row[1])
        begin: str | None = only
        end: str | None = only
        if position == 0 and only is None:
            begin = attributes.get(ATTR_FROM_SECTION)
        if position == len(numbers) - 1 and only is None:
            end = attributes.get(ATTR_TO_SECTION)
        parts.append(section_slice(content, begin, end))
    return PAGE_SEPARATOR.join(parts)


def reconstruct(index: sqlite3.Connection, text: str) -> Reconstruction:
    counters: Counter[str] = Counter()
    expanded: str = PAGES_TAG_REGEX.sub(lambda match: expand_pages_tag(index, match.group(1), counters), text)
    ratio: float = 0.0
    if counters["total"]:
        ratio = counters["missing"] / counters["total"]
    return Reconstruction(text=expanded, missing_ratio=ratio)


def page_url(title: str) -> str:
    return PAGE_URL_TEMPLATE.format(title=quote(title.replace(" ", "_"), safe="/:()',"))


def people_summary(metadata: TextMetadata) -> str:
    people: list[str] = list(metadata.authors)
    people += [f"{name} [Translator]" for name in metadata.translators]
    people += [f"{name} [Editor]" for name in metadata.editors]
    return "; ".join(people)


def dump_retrieved_at() -> str:
    dump: Path = sorted(DUMP_DIR.glob("itwikisource-*-pages-articles.xml.bz2"))[-1]
    return datetime.fromtimestamp(dump.stat().st_mtime, UTC).isoformat(timespec="seconds")


def load_authors(index: sqlite3.Connection) -> dict[str, PersonDates]:
    return {
        title: PersonDates(death_year=death, birth_year=birth, floruit_year=floruit)
        for title, death, birth, floruit in index.execute(AUTHORS_SQL).fetchall()
    }


def register_text(
    manifest: sqlite3.Connection,
    title: str,
    content: str,
    metadata: TextMetadata,
    verdict: Verdict,
    retrieved_at: str,
) -> bool:
    payload: bytes = content.encode(TEXT_ENCODING)
    destination: Path = TEXTS_DIR / TEXT_FILE_TEMPLATE.format(digest=hashlib.sha1(title.encode(TEXT_ENCODING)).hexdigest())
    destination.write_bytes(payload)
    record: ManifestRecord = ManifestRecord(
        sha256=hashlib.sha256(payload).hexdigest(),
        kind=KIND_TEXT,
        local_path=destination.relative_to(ARTIFACTS_DIR).as_posix(),
        source=SOURCE_NAME,
        source_url=page_url(title),
        license=LICENSE_CC_BY_SA,
        license_url=LICENSE_URL,
        retrieved_at=retrieved_at,
        author=people_summary(metadata) or None,
        author_death_year=verdict.latest_death_year,
        lang=LANG_IT,
        excluded_reason=verdict.reason,
    )
    try:
        insert_record(manifest, record)
    except sqlite3.IntegrityError:
        destination.unlink(missing_ok=True)
        return False
    return True


def run() -> None:
    TEXTS_DIR.mkdir(parents=True, exist_ok=True)
    current_year: int = datetime.now(UTC).year
    index: sqlite3.Connection = sqlite3.connect(INDEX_PATH)
    manifest: sqlite3.Connection = open_manifest()
    authors: dict[str, PersonDates] = load_authors(index)
    known: set[str] = {url for (url,) in manifest.execute(KNOWN_URLS_SQL, (SOURCE_NAME,)).fetchall()}
    retrieved_at: str = dump_retrieved_at()
    stats: Counter[str] = Counter()
    seen: int = 0
    title: str
    quality: int | None
    text: str
    for title, quality, text in index.execute(MAIN_TEXTS_SQL, (NS_MAIN,)).fetchall():
        seen += 1
        if seen % PROGRESS_EVERY_TEXTS == 0:
            print(f"texts: {seen} | {dict(stats.most_common(8))}", flush=True)
        if quality is None or quality < MIN_QUALITY_PERCENT:
            stats["skipped_low_quality"] += 1
            continue
        if page_url(title) in known:
            stats["already_registered"] += 1
            continue
        metadata: TextMetadata = metadata_of(index, title, text)
        verdict: Verdict = judge(metadata, authors, current_year)
        reconstruction: Reconstruction = reconstruct(index, text)
        if verdict.reason is None and reconstruction.missing_ratio > MAX_MISSING_PAGE_RATIO:
            verdict = Verdict(REASON_INCOMPLETE_TRANSCLUSION, verdict.latest_death_year)
        if not register_text(manifest, title, reconstruction.text, metadata, verdict, retrieved_at):
            stats["duplicate_raw_content"] += 1
            continue
        stats[(verdict.reason or "included").split(REASON_SEPARATOR, 1)[0]] += 1
    index.close()
    manifest.close()
    print(f"done: {dict(stats.most_common())}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
