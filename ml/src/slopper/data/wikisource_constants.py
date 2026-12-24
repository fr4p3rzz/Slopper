from pathlib import Path
from typing import Final

import httpx

from slopper.paths import CONTACT, RAW_DIR

SOURCE_NAME: Final[str] = "wikisource_it"
CLIENT_NAME: Final[str] = "SlopperCorpusBuilder"
CLIENT_VERSION: Final[str] = "0.1"
USER_AGENT: Final[str] = f"{CLIENT_NAME}/{CLIENT_VERSION} ({CONTACT}) python-httpx/{httpx.__version__}"
REQUEST_TIMEOUT_SECONDS: Final[float] = 120.0
COURTESY_DELAY_SECONDS: Final[float] = 2.0

DUMPS_BASE_URL: Final[str] = "https://dumps.wikimedia.org/itwikisource"
CHECKSUMS_URL: Final[str] = f"{DUMPS_BASE_URL}/latest/itwikisource-latest-sha1sums.txt"
DUMP_FILE_PATTERN: Final[str] = r"^([0-9a-f]{40})\s+(itwikisource-(\d{8})-pages-articles\.xml\.bz2)$"
DATED_DUMP_URL_TEMPLATE: Final[str] = "{base}/{date}/{file_name}"

WIKISOURCE_RAW_DIR: Final[Path] = RAW_DIR / SOURCE_NAME
DUMP_DIR: Final[Path] = WIKISOURCE_RAW_DIR / "dump"
PARTIAL_SUFFIX: Final[str] = ".partial"
DOWNLOAD_CHUNK_BYTES: Final[int] = 1 << 20
PROGRESS_EVERY_BYTES: Final[int] = 50 << 20

HTTP_PARTIAL_CONTENT: Final[int] = 206
RANGE_HEADER: Final[str] = "Range"
RANGE_TEMPLATE: Final[str] = "bytes={start}-"
APPEND_MODE: Final[str] = "ab"
WRITE_MODE: Final[str] = "wb"

INDEX_PATH: Final[Path] = WIKISOURCE_RAW_DIR / "index.db"
NS_MAIN: Final[int] = 0
NS_AUTHOR: Final[int] = 102
NS_PAGE: Final[int] = 108
NS_INDEX: Final[int] = 110
INDEXED_NAMESPACES: Final[frozenset[int]] = frozenset({NS_MAIN, NS_AUTHOR, NS_PAGE, NS_INDEX})
XML_PAGE_TAG: Final[str] = "page"
XML_NAMESPACE_SEPARATOR: Final[str] = "}"
XML_END_EVENT: Final[str] = "end"
INSERT_BATCH_ROWS: Final[int] = 10_000
PROGRESS_EVERY_PAGES: Final[int] = 100_000
MAIN_QUALITY_PATTERN: Final[str] = r"\{\{\s*[Qq]ualità\s*\|[^}]*?avz\s*=\s*(\d+)\s*%"
PAGE_QUALITY_PATTERN: Final[str] = r'<pagequality\s+level="(\d)"'

WIKIDATA_SPARQL_URL: Final[str] = "https://query.wikidata.org/sparql"
WIKIDATA_ITEM_URL_PREFIX: Final[str] = "http://www.wikidata.org/entity/"
WIKISOURCE_SITE_IRI: Final[str] = "https://it.wikisource.org/"
WIKIDATA_DIR: Final[Path] = WIKISOURCE_RAW_DIR / "wikidata"
WIKIDATA_BATCH_FILE_TEMPLATE: Final[str] = "authors_{index:03d}.json"
WIKIDATA_BATCH_SIZE: Final[int] = 500
WIKIDATA_ACCEPT: Final[str] = "application/sparql-results+json"
HTTP_TOO_MANY_REQUESTS: Final[int] = 429
RETRY_AFTER_HEADER: Final[str] = "Retry-After"
DEFAULT_RETRY_AFTER_SECONDS: Final[float] = 60.0
SPARQL_LANGUAGE_TAG: Final[str] = "it"
WIKIDATA_YEAR_PATTERN: Final[str] = r"^(-?)(\d{1,4})-"
AUTHOR_QUERY_TEMPLATE: Final[str] = """SELECT ?name ?item ?death ?birth ?floruit WHERE {{
  VALUES ?name {{ {names} }}
  ?article schema:name ?name ;
           schema:isPartOf <{site}> ;
           schema:about ?item .
  OPTIONAL {{ ?item wdt:P570 ?death . }}
  OPTIONAL {{ ?item wdt:P569 ?birth . }}
  OPTIONAL {{ ?item wdt:P1317 ?floruit . }}
}}"""

TEXTS_DIR: Final[Path] = WIKISOURCE_RAW_DIR / "texts"
TEXT_FILE_TEMPLATE: Final[str] = "{digest}.wiki"
PAGE_URL_TEMPLATE: Final[str] = "https://it.wikisource.org/wiki/{title}"
LICENSE_URL: Final[str] = "https://creativecommons.org/licenses/by-sa/4.0/"
AUTHOR_PAGE_PREFIX: Final[str] = "Autore:"
INDEX_PAGE_PREFIX: Final[str] = "Indice:"
PAGE_PAGE_PREFIX: Final[str] = "Pagina:"
MIN_QUALITY_PERCENT: Final[int] = 75
MIN_PAGE_QUALITY_LEVEL: Final[int] = 3
MAX_MISSING_PAGE_RATIO: Final[float] = 0.1
PROGRESS_EVERY_TEXTS: Final[int] = 10_000

HEADER_TEMPLATE_PATTERN: Final[str] = r"\{\{\s*Intestazione\s*\n(.*?)\n\}\}"
INCLUDED_HEADER_PATTERN: Final[str] = r"\{\{\s*IncludiIntestazione"
INDEX_HEADER_PATTERN: Final[str] = r"\{\{\s*:?MediaWiki:Proofreadpage_index_template\s*\n(.*?)\n\}\}"
TEMPLATE_FIELD_PATTERN: Final[str] = r"^\|[ \t]*([^=\n]+?)[ \t]*=[ \t]*(.*?)[ \t]*$"
PAGES_TAG_PATTERN: Final[str] = r"<pages\s+([^>]*?)/?>"
TAG_ATTRIBUTE_PATTERN: Final[str] = r"(\w+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|(\S+))"
NOINCLUDE_PATTERN: Final[str] = r"(?s)<noinclude>.*?</noinclude>"
SECTION_BEGIN_TEMPLATE: Final[str] = r"<section\s+begin\s*=\s*[\"']?{name}[\"']?\s*/>"
SECTION_END_TEMPLATE: Final[str] = r"<section\s+end\s*=\s*[\"']?{name}[\"']?\s*/>"
WIKILINK_PATTERN: Final[str] = r"\[\[(?:[^|\]]*:)?([^|\]]+)(?:\|[^\]]*)?\]\]"
INLINE_TEMPLATE_PATTERN: Final[str] = r"\{\{[^{}]*\}\}"
YEAR_PATTERN: Final[str] = r"(?<!\d)(\d{3,4})(?!\d)"
CENTURY_PATTERN: Final[str] = r"\b([IVXL]+)\s+secolo\b"
PERSON_SEPARATOR: Final[str] = "/"
PAGE_SEPARATOR: Final[str] = "\n"

FIELD_AUTHOR: Final[str] = "Nome e cognome dell'autore"
FIELD_TRANSLATOR: Final[str] = "Nome e cognome del traduttore"
FIELD_EDITOR: Final[str] = "Nome e cognome del curatore"
FIELD_YEAR: Final[str] = "Anno di pubblicazione"
FIELD_ISSUER: Final[str] = "Organismo emittente"
INDEX_FIELD_AUTHOR: Final[str] = "Autore"
INDEX_FIELD_TRANSLATOR: Final[str] = "Traduttore"
INDEX_FIELD_EDITOR: Final[str] = "Curatore"
INDEX_FIELD_YEAR: Final[str] = "Anno"
ATTR_INDEX: Final[str] = "index"
ATTR_FROM: Final[str] = "from"
ATTR_TO: Final[str] = "to"
ATTR_FROM_SECTION: Final[str] = "fromsection"
ATTR_TO_SECTION: Final[str] = "tosection"
ATTR_ONLY_SECTION: Final[str] = "onlysection"

ANONYMOUS_NAMES: Final[frozenset[str]] = frozenset({"anonimo", "anonimi", "ignoto", "anonymous"})
VARIOUS_NAMES: Final[frozenset[str]] = frozenset({"autori vari", "aa. vv.", "aa.vv.", "vari"})
EU_ANONYMOUS_LAST_PROTECTED_OFFSET: Final[int] = 70
MAX_HUMAN_LIFESPAN_YEARS: Final[int] = 120

REASON_MISSING_METADATA: Final[str] = "missing_metadata"
REASON_OFFICIAL_DOCUMENT: Final[str] = "official_document"
REASON_UNVERIFIED_PERSON: Final[str] = "unverified_person"
REASON_PROTECTED_PERSON: Final[str] = "person_died_after_eu_term"
REASON_ANONYMOUS_TOO_RECENT: Final[str] = "anonymous_too_recent"
REASON_VARIOUS_AUTHORS: Final[str] = "various_authors_unverified"
REASON_MODERN_EDITION: Final[str] = "modern_edition"
REASON_INCOMPLETE_TRANSCLUSION: Final[str] = "incomplete_transclusion"
REASON_SEPARATOR: Final[str] = ":"
TITLE_SEPARATOR: Final[str] = "/"
