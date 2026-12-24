from typing import Final

DEFAULT_MODEL: Final[str] = "opium"
DEFAULT_LANGUAGE: Final[str] = "it"
DEFAULT_FORM: Final[str] = "verse"

DEFAULT_TEMPERATURE: Final[float] = 0.8
MIN_TEMPERATURE: Final[float] = 0.0
MAX_TEMPERATURE: Final[float] = 2.0
DEFAULT_TOP_K: Final[int] = 40
MIN_TOP_K: Final[int] = 0
MAX_TOP_K: Final[int] = 1_000
DEFAULT_TOP_P: Final[float] = 0.95
MIN_TOP_P: Final[float] = 0.05
MAX_TOP_P: Final[float] = 1.0
DEFAULT_REPETITION_PENALTY: Final[float] = 1.2
MIN_REPETITION_PENALTY: Final[float] = 1.0
MAX_REPETITION_PENALTY: Final[float] = 2.0
REPETITION_WINDOW: Final[int] = 64
DEFAULT_LENGTH: Final[int] = 100
MIN_LENGTH: Final[int] = 1
MAX_LENGTH: Final[int] = 400
DEFAULT_VARIANTS: Final[int] = 3
MIN_VARIANTS: Final[int] = 1
MAX_VARIANTS: Final[int] = 8
MAX_SEED: Final[int] = 99_999

COMMAND_PREFIX: Final[str] = "/"
COMMAND_HELP: Final[str] = "help"
COMMAND_QUIT: Final[str] = "quit"
COMMAND_MODEL: Final[str] = "model"
COMMAND_LANGUAGE: Final[str] = "lang"
COMMAND_FORM: Final[str] = "form"
COMMAND_TEMPERATURE: Final[str] = "temp"
COMMAND_TOP_K: Final[str] = "topk"
COMMAND_TOP_P: Final[str] = "topp"
COMMAND_REPETITION: Final[str] = "rep"
COMMAND_LENGTH: Final[str] = "len"
COMMAND_VARIANTS: Final[str] = "n"
COMMAND_SEED: Final[str] = "seed"
COMMAND_AGAIN: Final[str] = "again"
COMMAND_SAVE: Final[str] = "save"
COMMAND_SETTINGS: Final[str] = "settings"
SEED_RANDOM: Final[str] = "random"

HELP_INTRO: Final[str] = (
    "Write the start of a text and press Enter: the poet continues it. "
    "An empty line lets it start from nothing. Lines starting with / are commands."
)
HELP_DETAIL_HINT: Final[str] = "/help <command> explains a command in detail, for example /help temp"
HELP_SECTIONS: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    ("WRITING", (COMMAND_AGAIN, COMMAND_SAVE)),
    ("POET", (COMMAND_MODEL, COMMAND_LANGUAGE)),
    ("STYLE", (COMMAND_TEMPERATURE, COMMAND_TOP_K, COMMAND_TOP_P, COMMAND_REPETITION)),
    ("OUTPUT", (COMMAND_LENGTH, COMMAND_VARIANTS, COMMAND_SEED)),
    ("SESSION", (COMMAND_SETTINGS, COMMAND_HELP, COMMAND_QUIT)),
)
HELP_ENTRIES: Final[dict[str, tuple[str, str, str]]] = {
    COMMAND_AGAIN: (
        "/again",
        "new variants of the last prompt",
        "Writes the last prompt again with new dice. With a fixed /seed the result is the same, "
        "so use /seed random first if you want something new.",
    ),
    COMMAND_SAVE: (
        "/save N",
        "keep variant N among your favorites",
        "Appends variant N of the last result to the favorites file in the data directory, together with "
        "the poet, the prompt, the seed and every setting, so the same text can be written again later.",
    ),
    COMMAND_MODEL: (
        "/model NAME",
        "switch poet: cyanide or opium",
        "Wakes another poet from its latest checkpoint. Cyanide is small and quick, with a short memory; "
        "Opium is larger, keeps the subject for longer and writes more fluent verse.",
    ),
    COMMAND_LANGUAGE: (
        "/lang it|en",
        "language of the next texts",
        "Every text starts with a hidden language tag. It tells the poet which half of its reading to draw "
        "from; a prompt in the other language still works, but the poet tends to drift back.",
    ),
    COMMAND_FORM: (
        "/form prose|drama|verse",
        "shape of the next texts",
        "After the language tag comes a hidden form tag. Prose writes paragraphs, drama writes lines "
        "spoken by named characters, verse writes short lines that break like poems.",
    ),
    COMMAND_TEMPERATURE: (
        "/temp 0.8",
        "how bold the word choice is",
        "Scales the odds of every candidate word before the draw. At 0 the poet always takes the likeliest "
        "word and soon loops; around 0.7-0.9 it stays coherent but surprising; above 1.2 it becomes a fever "
        "dream of invented words. Range 0-2.",
    ),
    COMMAND_TOP_K: (
        "/topk 40",
        "pick only among the k likeliest words",
        "Before the draw, every word outside the k likeliest is discarded, which cuts away the rare words "
        "that derail a sentence. Lower is safer, higher is freer; 0 turns the filter off. Range 0-1000.",
    ),
    COMMAND_TOP_P: (
        "/topp 0.95",
        "pick only among the words that make up this share of odds",
        "Keeps the likeliest words until their odds add up to this share. Unlike /topk the pool adapts: "
        "it is narrow where the next word is obvious and wide where many words fit. 1 turns it off. "
        "Range 0.05-1.",
    ),
    COMMAND_REPETITION: (
        "/rep 1.2",
        "penalty for repeating recent words",
        "Makes every word used in the last 64 tokens less likely. Small poets love loops such as "
        "'and the sun was a little, and the sun was a little'; 1.1-1.3 breaks them, higher values push "
        "the poet away from its own subject. 1 turns it off. Range 1-2.",
    ),
    COMMAND_LENGTH: (
        "/len 100",
        "tokens to write",
        "How many tokens the poet adds; a token is a word or a piece of a word, about two thirds of a word "
        "on average. The poet may stop earlier when it decides the text is over. Range 1-400.",
    ),
    COMMAND_VARIANTS: (
        "/n 3",
        "variants for each prompt",
        "How many different continuations to write at once from the same prompt. They are written in "
        "parallel, so more variants cost little extra time. Range 1-8.",
    ),
    COMMAND_SEED: (
        "/seed 7|random",
        "fix the dice or roll them freely",
        "The draws come from a random generator. A fixed seed makes every result repeatable: same prompt, "
        "same settings, same text. random picks a new seed each time and shows it under the result.",
    ),
    COMMAND_SETTINGS: (
        "/settings",
        "show the poet and the current settings",
        "Shows which poet is awake, from which training run and step, on which device, and every value "
        "set with the commands above.",
    ),
    COMMAND_HELP: (
        "/help COMMAND",
        "this guide",
        "Without a command it lists every command; with one it explains that command in detail.",
    ),
    COMMAND_QUIT: (
        "/quit",
        "leave",
        "Closes the console. Ctrl+D does the same.",
    ),
}
TITLE_HELP: Final[str] = "HELP"
TITLE_HELP_DETAIL: Final[str] = "HELP · {usage}"

PROMPT_MARKER: Final[str] = "{model} · {lang} > "
TITLE_VARIANT: Final[str] = "VARIANT {index}"
TITLE_SETTINGS: Final[str] = "SETTINGS"
TITLE_WELCOME: Final[str] = "SLOPPER"
FAVORITES_FILE_NAME: Final[str] = "favorites.jsonl"
STYLE_PROMPT: Final[str] = "bold"
STYLE_CONTINUATION: Final[str] = "magenta"
STYLE_NOTE: Final[str] = "dim"
STYLE_ERROR: Final[str] = "red"
