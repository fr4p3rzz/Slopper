import re
import sqlite3
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

import mwparserfromhell
from mwparserfromhell.nodes import (
    Comment,
    ExternalLink,
    Heading,
    HTMLEntity,
    Node,
    Tag,
    Template,
    Text,
    Wikilink,
)
from mwparserfromhell.wikicode import Wikicode

from slopper.data.body_scrub import scrub_text
from slopper.data.constants import TEXT_ENCODING
from slopper.data.manifest import (
    DerivedRecord,
    clear_exclusion,
    insert_derived,
    mark_excluded,
    open_manifest,
    sha256_of_bytes,
    source_url_of_derived,
    utc_now_iso,
)
from slopper.data.text_normalize import normalize_text
from slopper.data.wikisource_clean_constants import (
    BLOCK_TAG_PATTERN,
    BLOCK_TEMPLATES,
    CELL_SEPARATOR,
    CELL_TAGS,
    CLEAN_FILE_TEMPLATE,
    CLEAN_WIKISOURCE_DIR,
    CREDIT_NOTE_TEMPLATE,
    DETACHED_INITIAL_PATTERN,
    DROPPED_LINK_NAMESPACES,
    DROPPED_TAGS,
    DUPLICATE_REASON_LIKE,
    HARD_BREAK,
    INLINE_SPACE_RUN_PATTERN,
    INLINE_TAG_PATTERN,
    LINE_BREAK,
    LEFTOVER_TAG_PATTERN,
    LINE_BREAK,
    LINE_BREAK_TAGS,
    LINK_NAMESPACE_SEPARATOR,
    LINK_PARAM_SEPARATOR,
    LINE_INDENT_MARKER_PATTERN,
    LIST_MARKER_TAGS,
    MAGIC_WORD_PATTERN,
    MAX_INITIAL_LETTERS,
    MAX_RENDER_PASSES,
    MIN_CLEAN_CHARACTERS,
    NO_BREAK_SPACE,
    PAGE_URL_PREFIX,
    PARAGRAPH_BREAK,
    PARSER_FUNCTION_PREFIX,
    POEM_TAG,
    PROCESSOR_NAME,
    PROCESSOR_VERSION,
    PROGRESS_EVERY_FILES,
    REASON_DUPLICATE_CONTENT,
    REASON_SEPARATOR,
    REASON_TOO_SHORT,
    ROW_TAG,
    SOURCE_PARAGRAPH_BREAK_PATTERN,
    SPACE,
    TEMPLATE_DISPLAY_PARAMS,
    TEMPLATE_OPEN,
    WIKI_QUOTE_PATTERN,
)
from slopper.data.wikisource_constants import SOURCE_NAME
from slopper.paths import ARTIFACTS_DIR

MAGIC_WORD_REGEX: re.Pattern[str] = re.compile(MAGIC_WORD_PATTERN)
INLINE_SPACE_RUN_REGEX: re.Pattern[str] = re.compile(INLINE_SPACE_RUN_PATTERN)
BLOCK_TAG_REGEX: re.Pattern[str] = re.compile(BLOCK_TAG_PATTERN)
INLINE_TAG_REGEX: re.Pattern[str] = re.compile(INLINE_TAG_PATTERN)
SOURCE_PARAGRAPH_BREAK_REGEX: re.Pattern[str] = re.compile(SOURCE_PARAGRAPH_BREAK_PATTERN)
DETACHED_INITIAL_REGEX: re.Pattern[str] = re.compile(DETACHED_INITIAL_PATTERN)
LEFTOVER_TAG_REGEX: re.Pattern[str] = re.compile(LEFTOVER_TAG_PATTERN)
WIKI_QUOTE_REGEX: re.Pattern[str] = re.compile(WIKI_QUOTE_PATTERN)
LINE_INDENT_MARKER_REGEX: re.Pattern[str] = re.compile(LINE_INDENT_MARKER_PATTERN)

SOURCE_ROWS_SQL: str = (
    "SELECT sha256, local_path, source_url FROM files "
    "WHERE source = ? AND (excluded_reason IS NULL OR excluded_reason = ? OR excluded_reason LIKE ?) "
    "ORDER BY local_path"
)
DONE_PARENTS_SQL: str = "SELECT parent_sha256 FROM derived_files WHERE processor = ? AND processor_version = ?"


def template_name(template: Template) -> str:
    name: str = str(template.name).strip().replace("_", SPACE)
    if not name:
        return name
    return name[0].upper() + name[1:]


def render_template(template: Template, dropped: Counter[str]) -> str:
    name: str = template_name(template)
    params: tuple[str, ...] | None = TEMPLATE_DISPLAY_PARAMS.get(name)
    if params is None:
        if not name.startswith(PARSER_FUNCTION_PREFIX):
            dropped[name] += 1
        return ""
    key: str
    for key in params:
        if template.has(key):
            return as_block(name, render(template.get(key).value, dropped))
    return ""


def as_block(name: str, content: str) -> str:
    if name in BLOCK_TEMPLATES:
        return HARD_BREAK + content + HARD_BREAK
    return content


def render_wikilink(link: Wikilink, dropped: Counter[str]) -> str:
    target: str = str(link.title).strip()
    namespace: str = target.split(LINK_NAMESPACE_SEPARATOR, 1)[0].strip().lower()
    if LINK_NAMESPACE_SEPARATOR in target and namespace in DROPPED_LINK_NAMESPACES:
        return image_initial(link)
    if link.text is not None:
        return render(link.text, dropped)
    return target.rsplit(LINK_NAMESPACE_SEPARATOR, 1)[-1]


def image_initial(link: Wikilink) -> str:
    if link.text is None:
        return ""
    alternative: str = str(link.text).rsplit(LINK_PARAM_SEPARATOR, 1)[-1].strip()
    if len(alternative) <= MAX_INITIAL_LETTERS and alternative.isalpha():
        return alternative
    return ""


def render_tag(tag: Tag, dropped: Counter[str]) -> str:
    name: str = str(tag.tag).strip().lower()
    if name in DROPPED_TAGS:
        return ""
    if name in LINE_BREAK_TAGS:
        return HARD_BREAK
    if name in LIST_MARKER_TAGS and tag.wiki_markup:
        return HARD_BREAK
    if tag.contents is None:
        return ""
    inner: str = render(tag.contents, dropped)
    if name in CELL_TAGS:
        return inner + CELL_SEPARATOR
    if name == ROW_TAG:
        return inner + HARD_BREAK
    if name == POEM_TAG:
        return HARD_BREAK + inner.strip(LINE_BREAK).replace(LINE_BREAK, HARD_BREAK) + HARD_BREAK
    return inner


def render_node(node: Node, dropped: Counter[str]) -> str:
    if isinstance(node, Text):
        return node.value
    if isinstance(node, Tag):
        return render_tag(node, dropped)
    if isinstance(node, Template):
        return render_template(node, dropped)
    if isinstance(node, Wikilink):
        return render_wikilink(node, dropped)
    if isinstance(node, HTMLEntity):
        return node.normalize()
    if isinstance(node, Heading):
        return PARAGRAPH_BREAK + render(node.title, dropped).strip() + PARAGRAPH_BREAK
    if isinstance(node, ExternalLink) and node.title is not None:
        return render(node.title, dropped)
    if isinstance(node, Comment):
        return ""
    return ""


def render(code: Wikicode, dropped: Counter[str]) -> str:
    return "".join(render_node(node, dropped) for node in code.nodes)


def wikitext_to_plain(wikitext: str, dropped: Counter[str]) -> str:
    unformatted: str = INLINE_TAG_REGEX.sub("", BLOCK_TAG_REGEX.sub(HARD_BREAK, wikitext))
    rendered: str = render(mwparserfromhell.parse(unformatted), dropped)
    passes: int = 1
    while TEMPLATE_OPEN in rendered and passes < MAX_RENDER_PASSES:
        rendered = render(mwparserfromhell.parse(rendered), dropped)
        passes += 1
    paragraphs: list[str] = SOURCE_PARAGRAPH_BREAK_REGEX.split(rendered)
    plain: str = PARAGRAPH_BREAK.join(paragraph.replace(LINE_BREAK, SPACE) for paragraph in paragraphs)
    plain = plain.replace(HARD_BREAK, LINE_BREAK)
    plain = LEFTOVER_TAG_REGEX.sub("", plain)
    plain = WIKI_QUOTE_REGEX.sub("", plain)
    plain = MAGIC_WORD_REGEX.sub("", plain).replace(NO_BREAK_SPACE, SPACE)
    plain = INLINE_SPACE_RUN_REGEX.sub(SPACE, plain)
    lines: list[str] = [LINE_INDENT_MARKER_REGEX.sub("", line.strip()) for line in plain.split(LINE_BREAK)]
    return normalize_text(DETACHED_INITIAL_REGEX.sub(r"\1", LINE_BREAK.join(lines)))


def title_of_url(source_url: str) -> str:
    return unquote(source_url.removeprefix(PAGE_URL_PREFIX)).replace("_", SPACE)


def exclude(connection: sqlite3.Connection, sha256: str, destination: Path, reason: str, stats: Counter[str]) -> None:
    mark_excluded(connection, sha256, reason)
    destination.unlink(missing_ok=True)
    stats[reason.split(REASON_SEPARATOR, 1)[0]] += 1


def process_text(
    connection: sqlite3.Connection,
    row: tuple[str, str, str],
    stats: Counter[str],
    dropped: Counter[str],
    scrub_stats: Counter[str],
) -> None:
    sha256: str
    local_path: str
    source_url: str
    sha256, local_path, source_url = row
    destination: Path = CLEAN_WIKISOURCE_DIR / CLEAN_FILE_TEMPLATE.format(stem=Path(local_path).stem)
    wikitext: str = (ARTIFACTS_DIR / local_path).read_text(encoding=TEXT_ENCODING)
    plain: str = normalize_text(scrub_text(wikitext_to_plain(wikitext, dropped), False, scrub_stats))
    if len(plain) < MIN_CLEAN_CHARACTERS:
        exclude(connection, sha256, destination, REASON_TOO_SHORT, stats)
        return
    content: bytes = plain.encode(TEXT_ENCODING)
    content_sha256: str = sha256_of_bytes(content)
    twin_url: str | None = source_url_of_derived(connection, content_sha256)
    if twin_url is not None and twin_url != source_url:
        exclude(connection, sha256, destination, f"{REASON_DUPLICATE_CONTENT}{REASON_SEPARATOR}{twin_url}", stats)
        return
    destination.write_bytes(content)
    clear_exclusion(connection, sha256)
    record: DerivedRecord = DerivedRecord(
        sha256=content_sha256,
        parent_sha256=sha256,
        local_path=destination.relative_to(ARTIFACTS_DIR).as_posix(),
        processor=PROCESSOR_NAME,
        processor_version=PROCESSOR_VERSION,
        created_at=utc_now_iso(),
        credit_note=CREDIT_NOTE_TEMPLATE.format(title=title_of_url(source_url), url=source_url),
    )
    insert_derived(connection, record)
    stats["cleaned"] += 1


def run() -> None:
    CLEAN_WIKISOURCE_DIR.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection = open_manifest()
    rows: list[tuple[str, str, str]] = connection.execute(SOURCE_ROWS_SQL, (SOURCE_NAME, REASON_TOO_SHORT, DUPLICATE_REASON_LIKE)).fetchall()
    done: set[str] = {
        parent for (parent,) in connection.execute(DONE_PARENTS_SQL, (PROCESSOR_NAME, PROCESSOR_VERSION)).fetchall()
    }
    pending: list[tuple[str, str, str]] = [row for row in rows if row[0] not in done]
    print(f"sources: {len(rows)} | already cleaned: {len(done)} | to process: {len(pending)}", flush=True)
    stats: Counter[str] = Counter()
    dropped: Counter[str] = Counter()
    scrub_stats: Counter[str] = Counter()
    index: int
    row: tuple[str, str, str]
    for index, row in enumerate(pending, start=1):
        process_text(connection, row, stats, dropped, scrub_stats)
        if index % PROGRESS_EVERY_FILES == 0:
            print(f"processed: {index} | {dict(stats)}", flush=True)
    connection.close()
    print(f"done: {dict(stats)}")
    print(f"templates dropped (top 30): {dropped.most_common(30)}")
    print(f"scrubbed: {dict(scrub_stats.most_common())}")


def main() -> None:
    run()


if __name__ == "__main__":
    main()
