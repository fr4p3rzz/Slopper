import argparse
import json
import random
import readline
from dataclasses import asdict, dataclass, field
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from slopper.models.poet_constants import POET_PRESETS
from slopper.paths import FAVORITES_DIR
from slopper.talk import talk_constants as commands
from slopper.talk.engine import LoadedPoet, Settings, latest_checkpoint_of, load_poet, write
from slopper.talk.talk_constants import (
    COMMAND_HELP,
    COMMAND_PREFIX,
    DEFAULT_FORM,
    DEFAULT_LANGUAGE,
    DEFAULT_MODEL,
    FAVORITES_FILE_NAME,
    HELP_DETAIL_HINT,
    HELP_ENTRIES,
    HELP_INTRO,
    HELP_SECTIONS,
    MAX_LENGTH,
    MAX_REPETITION_PENALTY,
    MAX_SEED,
    MAX_TEMPERATURE,
    MAX_TOP_K,
    MAX_TOP_P,
    MAX_VARIANTS,
    MIN_LENGTH,
    MIN_REPETITION_PENALTY,
    MIN_TEMPERATURE,
    MIN_TOP_K,
    MIN_TOP_P,
    MIN_VARIANTS,
    PROMPT_MARKER,
    SEED_RANDOM,
    STYLE_CONTINUATION,
    STYLE_ERROR,
    STYLE_NOTE,
    STYLE_PROMPT,
    TITLE_HELP,
    TITLE_HELP_DETAIL,
    TITLE_SETTINGS,
    TITLE_VARIANT,
    TITLE_WELCOME,
)
from slopper.tokenizer.codec import SlopperTokenizer
from slopper.data.text_form_constants import FORMS
from slopper.tokenizer.constants import SAMPLE_LANGUAGES, SELECTED_MODEL_PATH

FAVORITES_PATH: Path = FAVORITES_DIR / FAVORITES_FILE_NAME


@dataclass(slots=True)
class Session:
    poet: LoadedPoet
    tokenizer: SlopperTokenizer
    lang: str = DEFAULT_LANGUAGE
    form: str = DEFAULT_FORM
    settings: Settings = field(default_factory=Settings)
    last_prompt: str | None = None
    last_seed: int = 0
    last_variants: list[str] = field(default_factory=list)


def bounded_number(text: str, kind: type, minimum: float, maximum: float) -> float:
    value: float = kind(text)
    if value < minimum or value > maximum:
        raise ValueError(f"must be between {minimum} and {maximum}")
    return value


def open_poet(name: str) -> LoadedPoet:
    if name not in POET_PRESETS:
        raise ValueError(f"unknown poet {name}; known: {', '.join(POET_PRESETS)}")
    checkpoint: Path | None = latest_checkpoint_of(name)
    if checkpoint is None:
        raise ValueError(f"{name} has not been trained yet: run slopper.train.pretrain --preset {name}")
    return load_poet(checkpoint)


def describe(session: Session) -> str:
    settings: Settings = session.settings
    seed: str = SEED_RANDOM if settings.seed is None else str(settings.seed)
    return (
        f"poet      {session.poet.name} · {session.poet.model.parameter_count() / 1e6:.1f}M parameters · "
        f"{session.poet.run} · step {session.poet.step} · {session.poet.device}\n"
        f"lang      {session.lang}\n"
        f"form      {session.form}\n"
        f"temp      {settings.temperature}\n"
        f"topk      {settings.top_k}\n"
        f"topp      {settings.top_p}\n"
        f"rep       {settings.repetition_penalty}\n"
        f"len       {settings.length}\n"
        f"n         {settings.variants}\n"
        f"seed      {seed}"
    )


def generate(console: Console, session: Session, prompt: str) -> None:
    seed: int = session.settings.seed if session.settings.seed is not None else random.randint(0, MAX_SEED)
    with console.status("dreaming…"):
        variants: list[str] = write(session.poet, session.tokenizer, prompt, session.lang, session.form, session.settings, seed)
    session.last_prompt = prompt
    session.last_seed = seed
    session.last_variants = variants
    index: int
    text: str
    for index, text in enumerate(variants, start=1):
        body: Text = Text(prompt, style=STYLE_PROMPT)
        body.append(text, style=STYLE_CONTINUATION)
        console.print(Panel(body, title=TITLE_VARIANT.format(index=index), title_align="left"))
    console.print(f"seed {seed} · /again for new variants · /save N to keep one", style=STYLE_NOTE)


def save_favorite(console: Console, session: Session, argument: str) -> None:
    if session.last_prompt is None:
        console.print("nothing written yet", style=STYLE_ERROR)
        return
    index: int = int(bounded_number(argument, int, 1, len(session.last_variants)))
    record: dict[str, object] = {
        "poet": session.poet.name,
        "run": session.poet.run,
        "step": session.poet.step,
        "lang": session.lang,
        "form": session.form,
        "prompt": session.last_prompt,
        "text": session.last_variants[index - 1],
        "seed": session.last_seed,
        "settings": asdict(session.settings),
    }
    FAVORITES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FAVORITES_PATH.open("a", encoding="utf-8") as favorites:
        favorites.write(json.dumps(record, ensure_ascii=False) + "\n")
    console.print(f"kept in {FAVORITES_PATH}", style=STYLE_NOTE)


def show_help(console: Console, topic: str) -> None:
    if topic:
        if topic not in HELP_ENTRIES:
            raise ValueError(f"no command /{topic}, try /{COMMAND_HELP}")
        usage: str
        summary: str
        detail: str
        usage, summary, detail = HELP_ENTRIES[topic]
        body: Text = Text(summary + "\n\n", style=STYLE_PROMPT)
        body.append(detail)
        console.print(Panel(body, title=TITLE_HELP_DETAIL.format(usage=usage), title_align="left"))
        return
    table: Table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style=STYLE_CONTINUATION, no_wrap=True)
    table.add_column()
    section: str
    names: tuple[str, ...]
    for section, names in HELP_SECTIONS:
        table.add_row(Text(section, style=STYLE_NOTE), "")
        name: str
        for name in names:
            table.add_row(HELP_ENTRIES[name][0], HELP_ENTRIES[name][1])
        table.add_row("", "")
    console.print(Panel(table, title=TITLE_HELP, title_align="left", subtitle=HELP_DETAIL_HINT, subtitle_align="left"))
    console.print(HELP_INTRO, style=STYLE_NOTE)


def run_command(console: Console, session: Session, line: str) -> bool:
    parts: list[str] = line.removeprefix(COMMAND_PREFIX).split(maxsplit=1)
    name: str = parts[0] if parts else COMMAND_HELP
    argument: str = parts[1].strip() if len(parts) > 1 else ""
    settings: Settings = session.settings
    match name:
        case commands.COMMAND_QUIT:
            return False
        case commands.COMMAND_HELP:
            show_help(console, argument.removeprefix(COMMAND_PREFIX))
        case commands.COMMAND_SETTINGS:
            console.print(Panel(describe(session), title=TITLE_SETTINGS, title_align="left"))
        case commands.COMMAND_MODEL:
            with console.status(f"waking {argument}…"):
                session.poet = open_poet(argument)
            console.print(describe(session).splitlines()[0], style=STYLE_NOTE)
        case commands.COMMAND_LANGUAGE:
            if argument not in SAMPLE_LANGUAGES:
                raise ValueError(f"language must be one of {', '.join(SAMPLE_LANGUAGES)}")
            session.lang = argument
        case commands.COMMAND_FORM:
            if argument not in FORMS:
                raise ValueError(f"form must be one of {', '.join(FORMS)}")
            session.form = argument
        case commands.COMMAND_TEMPERATURE:
            settings.temperature = bounded_number(argument, float, MIN_TEMPERATURE, MAX_TEMPERATURE)
        case commands.COMMAND_TOP_K:
            settings.top_k = int(bounded_number(argument, int, MIN_TOP_K, MAX_TOP_K))
        case commands.COMMAND_TOP_P:
            settings.top_p = bounded_number(argument, float, MIN_TOP_P, MAX_TOP_P)
        case commands.COMMAND_REPETITION:
            settings.repetition_penalty = bounded_number(argument, float, MIN_REPETITION_PENALTY, MAX_REPETITION_PENALTY)
        case commands.COMMAND_LENGTH:
            settings.length = int(bounded_number(argument, int, MIN_LENGTH, MAX_LENGTH))
        case commands.COMMAND_VARIANTS:
            settings.variants = int(bounded_number(argument, int, MIN_VARIANTS, MAX_VARIANTS))
        case commands.COMMAND_SEED:
            settings.seed = None if argument == SEED_RANDOM else int(bounded_number(argument, int, 0, MAX_SEED))
        case commands.COMMAND_AGAIN:
            if session.last_prompt is None:
                raise ValueError("nothing written yet")
            generate(console, session, session.last_prompt)
        case commands.COMMAND_SAVE:
            save_favorite(console, session, argument)
        case _:
            raise ValueError(f"unknown command /{name}, try /{COMMAND_HELP}")
    return True


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Talk with a trained poet in the terminal.")
    parser.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(POET_PRESETS))
    parser.add_argument("--lang", default=DEFAULT_LANGUAGE, choices=SAMPLE_LANGUAGES)
    arguments: argparse.Namespace = parser.parse_args()
    console: Console = Console()
    readline.parse_and_bind("tab: complete")
    with console.status(f"waking {arguments.model}…"):
        session: Session = Session(
            poet=open_poet(arguments.model), tokenizer=SlopperTokenizer(SELECTED_MODEL_PATH), lang=arguments.lang
        )
    console.print(Panel(describe(session), title=TITLE_WELCOME, title_align="left"))
    console.print(f"/{COMMAND_HELP} lists the commands", style=STYLE_NOTE)
    running: bool = True
    while running:
        try:
            line: str = console.input(PROMPT_MARKER.format(model=session.poet.name, lang=session.lang))
        except (EOFError, KeyboardInterrupt):
            break
        try:
            if line.startswith(COMMAND_PREFIX):
                running = run_command(console, session, line)
                continue
            generate(console, session, line)
        except ValueError as error:
            console.print(str(error), style=STYLE_ERROR)
    console.print("goodnight", style=STYLE_NOTE)


if __name__ == "__main__":
    main()
