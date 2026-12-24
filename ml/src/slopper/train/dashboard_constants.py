from typing import Final

REFRESH_PER_SECOND: Final[int] = 4
FOLLOW_POLL_SECONDS: Final[float] = 0.25
SPARK_LEVELS: Final[str] = "▁▂▃▄▅▆▇█"
SPARK_WIDTH: Final[int] = 50
SMALL_SPARK_WIDTH: Final[int] = 24
BAR_WIDTH: Final[int] = 20
SAMPLE_TEXT_WIDTH: Final[int] = 56
SPACE_MARK: Final[str] = "␣"
NEWLINE_MARK: Final[str] = "⏎"
SEPARATOR: Final[str] = " · "

TITLE_APP: Final[str] = "SLOPPER"
TITLE_LOSS: Final[str] = "LOSS"
TITLE_SAMPLES: Final[str] = "SAMPLES"
TITLE_GUESSES: Final[str] = "GUESSES"
TITLE_WEIGHTS: Final[str] = "WEIGHTS"
WAITING_TEXT: Final[str] = "waiting for events…"

COLOR_FRAME: Final[str] = "magenta"
COLOR_ACCENT: Final[str] = "bright_cyan"
COLOR_DIM: Final[str] = "grey50"
COLOR_GOOD: Final[str] = "green"
COLOR_BAD: Final[str] = "red"
COLOR_TARGET: Final[str] = "yellow"
VERDICT_DONE: Final[str] = "DONE"
VERDICT_PASSED: Final[str] = "PASSED"
VERDICT_FAILED: Final[str] = "FAILED"
SECONDS_PER_MINUTE: Final[int] = 60
MINUTES_PER_HOUR: Final[int] = 60
SAMPLE_MAX_LINES: Final[int] = 4
TITLE_EXAMPLE: Final[str] = "EXAMPLE"
TITLE_EVOLUTION: Final[str] = "EVOLUTION"
EVOLUTION_GUESS_TOP: Final[int] = 3
