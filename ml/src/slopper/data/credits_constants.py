from pathlib import Path
from typing import Final

from slopper.paths import CREDITS_DIR

SUMMARY_PATH: Final[Path] = CREDITS_DIR / "CREDITS.md"
GUTENBERG_MARKDOWN_PATH: Final[Path] = CREDITS_DIR / "gutenberg.md"
GUTENBERG_TABLE_PATH: Final[Path] = CREDITS_DIR / "gutenberg.tsv"
WIKISOURCE_MARKDOWN_PATH: Final[Path] = CREDITS_DIR / "wikisource_it.md"
WIKISOURCE_TABLE_PATH: Final[Path] = CREDITS_DIR / "wikisource_it_pages.tsv"

EMAIL_PATTERN: Final[str] = r",?\s*(?:e-?mail:?\s*<?[\w.+-]+@[\w.-]+>?|<?[\w.+-]+@[\w-]+(?:\.[\w-]+)+>?)"
TSV_SEPARATOR: Final[str] = "\t"
TSV_FORBIDDEN_PATTERN: Final[str] = r"[\t\r\n]+"
PERSON_SEPARATOR: Final[str] = "; "
TITLE_SEPARATOR: Final[str] = "/"
UNKNOWN_AUTHOR: Final[str] = "Unknown"
NEWLINE: Final[str] = "\n"

GUTENBERG_TABLE_HEADER: Final[tuple[str, ...]] = ("book_id", "title", "authors", "url", "license", "volunteer_credits")
WIKISOURCE_TABLE_HEADER: Final[tuple[str, ...]] = ("page_title", "people", "url", "license", "changes")
GUTENBERG_LICENSE_LABEL: Final[str] = "Public domain"
WIKISOURCE_LICENSE_LABEL: Final[str] = "CC BY-SA 4.0"
WIKISOURCE_CHANGES: Final[str] = (
    "page scans reassembled, wiki markup and editorial notes removed, converted to plain text"
)

SUMMARY_TEMPLATE: Final[str] = """# Credits

This corpus was built with Slopper from the sources below. Each one is the work of volunteers and is
offered freely: please consider supporting them.

| Source | What it provided | Texts used | License | Support |
|---|---|---|---|---|
| [Project Gutenberg](https://www.gutenberg.org/) | Public domain books | {gutenberg_count} | Public domain | [Donate](https://www.gutenberg.org/donate/) |
| [Wikisource (Italian)](https://it.wikisource.org/) | Proofread transcriptions of public domain texts | {wikisource_count} pages from {wikisource_works} works | CC BY-SA 4.0 | [Donate to Wikimedia](https://donate.wikimedia.org/) |
| [Wikidata](https://www.wikidata.org/) | Death years used to verify the public domain term | {wikidata_count} people | CC0 | [Donate to Wikimedia](https://donate.wikimedia.org/) |

## Project Gutenberg
The texts listed in [gutenberg.md](gutenberg.md) were obtained from Project Gutenberg. They are in the
public domain in the EU. Header, footer and license text were removed, so these files are not
Project Gutenberg eBooks; "Project Gutenberg" is a registered trademark of the Project Gutenberg
Literary Archive Foundation. The volunteers who produced each eBook are named next to it when the
eBook credits them (contact details removed). A machine-readable list is in [gutenberg.tsv](gutenberg.tsv).

## Wikisource (Italian)
The transcriptions listed in [wikisource_it.md](wikisource_it.md) are by the contributors of Italian
Wikisource and are licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
The underlying works are in the public domain. Changes made: {wikisource_changes}.
Anything derived from these texts must keep this attribution and the same license.
Every page, with its link, is in [wikisource_it_pages.tsv](wikisource_it_pages.tsv).

## Wikidata
Dates of death of authors, translators and editors were taken from Wikidata (CC0) to check that every
person credited on a text died at least 70 years ago.

Generated on {generated_on} from manifest {manifest_hash}.
"""
GUTENBERG_MARKDOWN_HEADER: Final[str] = "# Project Gutenberg texts\n\nTitle — authors — link — volunteers who produced the eBook.\n"
GUTENBERG_ENTRY_TEMPLATE: Final[str] = "- *{title}* — {authors} — <{url}>"
GUTENBERG_VOLUNTEERS_TEMPLATE: Final[str] = " — {credits}"
WIKISOURCE_MARKDOWN_HEADER: Final[str] = (
    "# Italian Wikisource works\n\nTranscriptions by the contributors of Italian Wikisource, CC BY-SA 4.0.\n"
    "Work — people credited — link — pages used. Every page is listed in wikisource_it_pages.tsv.\n"
)
WIKISOURCE_ENTRY_TEMPLATE: Final[str] = "- *{title}* — {people} — <{url}> — {pages} pages"

SOURCE_GUTENBERG: Final[str] = "gutenberg"
SOURCE_WIKISOURCE: Final[str] = "wikisource_it"
