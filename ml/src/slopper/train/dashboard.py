import argparse
import time
from dataclasses import dataclass, field
from pathlib import Path

from rich.console import Console, Group, RenderableType
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from slopper.paths import RUNS_DIR
from slopper.train.dashboard_constants import (
    BAR_WIDTH,
    COLOR_ACCENT,
    COLOR_BAD,
    COLOR_DIM,
    COLOR_FRAME,
    COLOR_GOOD,
    COLOR_TARGET,
    FOLLOW_POLL_SECONDS,
    NEWLINE_MARK,
    REFRESH_PER_SECOND,
    SAMPLE_MAX_LINES,
    SAMPLE_TEXT_WIDTH,
    SEPARATOR,
    SMALL_SPARK_WIDTH,
    SPACE_MARK,
    SPARK_LEVELS,
    SPARK_WIDTH,
    TITLE_APP,
    TITLE_EXAMPLE,
    TITLE_GUESSES,
    TITLE_LOSS,
    TITLE_SAMPLES,
    TITLE_WEIGHTS,
    MINUTES_PER_HOUR,
    SECONDS_PER_MINUTE,
    VERDICT_DONE,
    VERDICT_FAILED,
    VERDICT_PASSED,
    WAITING_TEXT,
)
from slopper.train.events import Event, EventFollower
from slopper.train import train_constants as kinds
from slopper.train.train_constants import EVENTS_FILE_NAME


def sparkline(values: list[float], width: int) -> str:
    if not values:
        return ""
    bucket: float = max(len(values) / width, 1.0)
    points: list[float] = []
    index: int
    for index in range(min(width, len(values))):
        start: int = int(index * bucket)
        chunk: list[float] = values[start : max(int((index + 1) * bucket), start + 1)]
        points.append(sum(chunk) / len(chunk))
    low: float = min(points)
    span: float = max(points) - low
    top: int = len(SPARK_LEVELS) - 1
    return "".join(SPARK_LEVELS[0 if span == 0 else round((point - low) / span * top)] for point in points)


def format_duration(seconds: int) -> str:
    minutes: int
    remainder: int
    minutes, remainder = divmod(int(seconds), SECONDS_PER_MINUTE)
    hours: int
    hours, minutes = divmod(minutes, MINUTES_PER_HOUR)
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m {remainder:02d}s"


def bar(share: float, width: int) -> str:
    filled: int = round(max(0.0, min(share, 1.0)) * width)
    return "█" * filled + "·" * (width - filled)


def visible(text: str, width: int) -> str:
    flat: str = text.replace("\n", f" {NEWLINE_MARK} ")
    if len(flat) <= width:
        return flat
    return flat[: width - 1] + "…"


def clip_lines(text: str, max_lines: int) -> str:
    lines: list[str] = text.split("\n")
    if len(lines) <= max_lines:
        return text
    return "\n".join(lines[:max_lines]) + " …"


def sample_text(prompt: str, continuation: str) -> Text:
    return Text(prompt, style="bold") + Text(clip_lines(continuation, SAMPLE_MAX_LINES), style=COLOR_ACCENT)


@dataclass(slots=True)
class DashboardState:
    run: Event = field(default_factory=dict)
    last_step: Event = field(default_factory=dict)
    losses: list[float] = field(default_factory=list)
    rates: list[float] = field(default_factory=list)
    validation: Event = field(default_factory=dict)
    validation_history: dict[str, list[float]] = field(default_factory=dict)
    samples: dict[str, list[tuple[int, str]]] = field(default_factory=dict)
    guess: Event = field(default_factory=dict)
    weights: Event = field(default_factory=dict)
    gradient_norms: list[float] = field(default_factory=list)
    update_ratios: list[float] = field(default_factory=list)
    end: Event = field(default_factory=dict)

    def consume(self, event: Event) -> None:
        kind: str = event.get("kind", "")
        match kind:
            case kinds.EVENT_RUN:
                self.run = event
            case kinds.EVENT_STEP:
                self.last_step = event
                self.losses.append(event["loss"])
                self.rates.append(event["lr"])
            case kinds.EVENT_VALIDATION:
                self.validation = event
                lang: str
                value: float
                for lang, value in event["losses"].items():
                    self.validation_history.setdefault(lang, []).append(value)
            case kinds.EVENT_SAMPLE:
                self.samples.setdefault(event["prompt"], []).append((event["step"], event["text"]))
            case kinds.EVENT_GUESS:
                self.guess = event
            case kinds.EVENT_WEIGHTS:
                self.weights = event
                self.gradient_norms.append(event["gradient_norm"])
                self.update_ratios.append(event["update_ratio"])
            case kinds.EVENT_END:
                self.end = event

    def header(self) -> Text:
        if not self.run:
            return Text(WAITING_TEXT, style=COLOR_DIM)
        parts: list[str] = [self.run.get("name", ""), f"{self.run.get('parameters', 0) / 1e6:.1f}M parameters"]
        if self.last_step:
            parts.append(f"step {self.last_step['step']}/{self.last_step['total']}")
            parts.append(f"{self.last_step['tokens_per_second'] / 1000:.0f}k tok/s")
            parts.append(f"VRAM {self.last_step['vram_mb']} MB")
            if "tokens_seen" in self.last_step:
                parts.append(f"{self.last_step['tokens_seen'] / 1e6:.0f}M tokens seen")
            if "eta_seconds" in self.last_step and not self.end:
                parts.append(f"ETA {format_duration(self.last_step['eta_seconds'])}")
        line: Text = Text(SEPARATOR.join(parts), style=COLOR_ACCENT)
        if self.end and "passed" not in self.end:
            line.append(f"{SEPARATOR}{VERDICT_DONE}", style=COLOR_GOOD)
        if self.end and "passed" in self.end:
            verdict: str = VERDICT_PASSED if self.end["passed"] else VERDICT_FAILED
            line.append(f"{SEPARATOR}{verdict}", style=COLOR_GOOD if self.end["passed"] else COLOR_BAD)
        return line

    def loss_panel(self) -> Panel:
        table: Table = Table.grid(padding=(0, 2))
        table.add_row("train", Text(sparkline(self.losses, SPARK_WIDTH), style=COLOR_ACCENT), f"{self.losses[-1]:.4f}" if self.losses else "")
        table.add_row("lr", Text(sparkline(self.rates, SPARK_WIDTH), style=COLOR_DIM), f"{self.rates[-1]:.1e}" if self.rates else "")
        lang: str
        history: list[float]
        for lang, history in self.validation_history.items():
            table.add_row(f"val {lang}", Text(sparkline(history, SPARK_WIDTH), style=COLOR_TARGET), f"{history[-1]:.4f}")
        return Panel(table, title=TITLE_LOSS, border_style=COLOR_FRAME, title_align="left")

    def samples_panel(self) -> Panel:
        rows: list[RenderableType] = []
        targets: list[str] = self.run.get("targets", [])
        index: int
        prompt: str
        for index, prompt in enumerate(self.samples):
            step: int
            text: str
            step, text = self.samples[prompt][-1]
            rows.append(Text(f"{TITLE_EXAMPLE} {index + 1}{SEPARATOR}step {step}", style=COLOR_DIM))
            rows.append(sample_text(prompt, text))
            if index < len(targets):
                rows.append(Text("target  ", style=COLOR_DIM) + Text(clip_lines(targets[index], SAMPLE_MAX_LINES), style=COLOR_TARGET))
        return Panel(Group(*rows) if rows else Text(WAITING_TEXT, style=COLOR_DIM), title=TITLE_SAMPLES, border_style=COLOR_FRAME, title_align="left")

    def guesses_panel(self) -> Panel:
        if not self.guess:
            return Panel(Text(WAITING_TEXT, style=COLOR_DIM), title=TITLE_GUESSES, border_style=COLOR_FRAME, title_align="left")
        table: Table = Table.grid(padding=(0, 2))
        table.add_row(Text(visible(self.guess["context"], SAMPLE_TEXT_WIDTH) + " ___", style="bold"), "", "")
        piece: str
        share: float
        for piece, share in self.guess["top"]:
            table.add_row(Text(piece.replace(" ", SPACE_MARK), style=COLOR_ACCENT), bar(share, BAR_WIDTH), f"{share * 100:.1f}%")
        return Panel(table, title=f"{TITLE_GUESSES}{SEPARATOR}step {self.guess['step']}", border_style=COLOR_FRAME, title_align="left")

    def weights_panel(self) -> Panel:
        if not self.weights:
            return Panel(Text(WAITING_TEXT, style=COLOR_DIM), title=TITLE_WEIGHTS, border_style=COLOR_FRAME, title_align="left")
        table: Table = Table.grid(padding=(0, 2))
        layers: list[dict[str, float]] = self.weights["layers"]
        largest: float = max(max(layer["attention"], layer["feed_forward"]) for layer in layers)
        table.add_row("embedding", "", f"{self.weights['embedding']:.2f}")
        index: int
        layer: dict[str, float]
        for index, layer in enumerate(layers):
            table.add_row(f"layer {index} attention", bar(layer["attention"] / largest, BAR_WIDTH), f"{layer['attention']:.2f}")
            table.add_row(f"layer {index} feed-forward", bar(layer["feed_forward"] / largest, BAR_WIDTH), f"{layer['feed_forward']:.2f}")
        table.add_row("gradient norm", Text(sparkline(self.gradient_norms, SMALL_SPARK_WIDTH), style=COLOR_ACCENT), f"{self.weights['gradient_norm']:.3f}")
        table.add_row("update ratio", Text(sparkline(self.update_ratios, SMALL_SPARK_WIDTH), style=COLOR_ACCENT), f"{self.weights['update_ratio']:.2e}")
        return Panel(table, title=f"{TITLE_WEIGHTS}{SEPARATOR}step {self.weights['step']}", border_style=COLOR_FRAME, title_align="left")

    def render(self) -> RenderableType:
        body: Group = Group(self.header(), self.loss_panel(), self.samples_panel(), self.guesses_panel(), self.weights_panel())
        return Panel(body, title=TITLE_APP, border_style=COLOR_FRAME, title_align="left")


class LiveDashboard:
    def __init__(self) -> None:
        self.state: DashboardState = DashboardState()
        self.live: Live = Live(get_renderable=self.state.render, refresh_per_second=REFRESH_PER_SECOND)

    def consume(self, event: Event) -> None:
        self.state.consume(event)

    def start(self) -> None:
        self.live.start()

    def stop(self) -> None:
        self.live.refresh()
        self.live.stop()


def latest_run() -> Path:
    runs: list[Path] = sorted(RUNS_DIR.glob(f"*/{EVENTS_FILE_NAME}"), key=lambda path: path.stat().st_mtime)
    if not runs:
        raise FileNotFoundError(f"no run with {EVENTS_FILE_NAME} in {RUNS_DIR}")
    return runs[-1]


def follow(path: Path) -> None:
    follower: EventFollower = EventFollower(path)
    dashboard: LiveDashboard = LiveDashboard()
    dashboard.start()
    try:
        while not dashboard.state.end:
            event: Event
            for event in follower.read_new():
                dashboard.consume(event)
            time.sleep(FOLLOW_POLL_SECONDS)
    except KeyboardInterrupt:
        pass
    dashboard.stop()
    follower.close()


def snapshot(path: Path) -> None:
    follower: EventFollower = EventFollower(path)
    state: DashboardState = DashboardState()
    event: Event
    for event in follower.read_new():
        state.consume(event)
    follower.close()
    Console().print(state.render())


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Show a Slopper training run in the terminal.")
    parser.add_argument("--run", type=Path, help="run directory; the most recent run by default")
    parser.add_argument("--snapshot", action="store_true", help="print the current state once and exit")
    arguments: argparse.Namespace = parser.parse_args()
    path: Path = arguments.run / EVENTS_FILE_NAME if arguments.run else latest_run()
    if arguments.snapshot:
        snapshot(path)
        return
    follow(path)


if __name__ == "__main__":
    main()
