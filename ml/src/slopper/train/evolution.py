import argparse
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console, Group, RenderableType
from rich.panel import Panel
from rich.text import Text

from slopper.train import train_constants as kinds
from slopper.train.dashboard import latest_run, sample_text
from slopper.train.dashboard_constants import (
    COLOR_DIM,
    COLOR_FRAME,
    EVOLUTION_GUESS_TOP,
    SEPARATOR,
    TITLE_EVOLUTION,
    TITLE_EXAMPLE,
)
from slopper.train.events import Event, EventFollower
from slopper.train.train_constants import EVENTS_FILE_NAME

PERCENT: int = 100


@dataclass(slots=True)
class RunHistory:
    name: str = ""
    losses: dict[int, float] = field(default_factory=dict)
    validation_steps: list[int] = field(default_factory=list)
    validation: list[dict[str, float]] = field(default_factory=list)
    guesses: dict[int, list[list[object]]] = field(default_factory=dict)
    samples: dict[str, list[tuple[int, str]]] = field(default_factory=dict)

    def consume(self, event: Event) -> None:
        match event.get("kind", ""):
            case kinds.EVENT_RUN:
                self.name = event["name"]
            case kinds.EVENT_STEP:
                self.losses[event["step"]] = event["loss"]
            case kinds.EVENT_VALIDATION:
                self.validation_steps.append(event["step"])
                self.validation.append(event["losses"])
            case kinds.EVENT_GUESS:
                self.guesses[event["step"]] = event["top"]
            case kinds.EVENT_SAMPLE:
                self.samples.setdefault(event["prompt"], []).append((event["step"], event["text"]))

    def validation_at(self, step: int) -> dict[str, float]:
        position: int = bisect_right(self.validation_steps, step)
        if position == 0:
            return {}
        return self.validation[position - 1]

    def describe(self, step: int) -> Text:
        parts: list[str] = [f"step {step}"]
        if step in self.losses:
            parts.append(f"train {self.losses[step]:.3f}")
        lang: str
        value: float
        for lang, value in self.validation_at(step).items():
            parts.append(f"val {lang} {value:.3f}")
        guess: list[list[object]] = self.guesses.get(step, [])[:EVOLUTION_GUESS_TOP]
        if guess:
            parts.append("next " + " ".join(f"{str(piece).strip() or repr(piece)} {float(share) * PERCENT:.0f}%" for piece, share in guess))
        return Text(SEPARATOR.join(parts), style=COLOR_DIM)


def load(path: Path) -> RunHistory:
    follower: EventFollower = EventFollower(path)
    history: RunHistory = RunHistory()
    event: Event
    for event in follower.read_new():
        history.consume(event)
    follower.close()
    return history


def example_panel(history: RunHistory, index: int, prompt: str) -> Panel:
    rows: list[RenderableType] = []
    step: int
    text: str
    for step, text in history.samples[prompt]:
        rows.append(history.describe(step))
        rows.append(sample_text(prompt, text))
        rows.append(Text(""))
    return Panel(Group(*rows), title=f"{TITLE_EXAMPLE} {index}", border_style=COLOR_FRAME, title_align="left")


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Show how each example evolved during a run.")
    parser.add_argument("--run", type=Path, help="run directory; the most recent run by default")
    parser.add_argument("--example", type=int, help="show only this example, counting from 1")
    arguments: argparse.Namespace = parser.parse_args()
    path: Path = arguments.run / EVENTS_FILE_NAME if arguments.run else latest_run()
    history: RunHistory = load(path)
    console: Console = Console()
    console.print(Text(f"{TITLE_EVOLUTION}{SEPARATOR}{history.name}", style="bold"))
    index: int
    prompt: str
    for index, prompt in enumerate(history.samples, start=1):
        if arguments.example is not None and arguments.example != index:
            continue
        console.print(example_panel(history, index, prompt))


if __name__ == "__main__":
    main()
