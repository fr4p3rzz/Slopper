import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

from slopper.data.constants import TEXT_ENCODING
from slopper.train.train_constants import EVENTS_FILE_NAME

Event = dict[str, Any]
EventSink = Callable[[Event], None]


class EventLog:
    def __init__(self, run_dir: Path) -> None:
        run_dir.mkdir(parents=True, exist_ok=True)
        self.path: Path = run_dir / EVENTS_FILE_NAME
        self.handle: TextIO = self.path.open("a", encoding=TEXT_ENCODING)
        self.sinks: list[EventSink] = []

    def subscribe(self, sink: EventSink) -> None:
        self.sinks.append(sink)

    def emit(self, kind: str, **fields: Any) -> None:
        event: Event = {"kind": kind, "time": datetime.now(UTC).isoformat(timespec="milliseconds"), **fields}
        self.handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.handle.flush()
        sink: EventSink
        for sink in self.sinks:
            sink(event)

    def close(self) -> None:
        self.handle.close()


class EventFollower:
    def __init__(self, path: Path) -> None:
        self.handle: TextIO = path.open("r", encoding=TEXT_ENCODING)
        self.pending: str = ""

    def read_new(self) -> list[Event]:
        self.pending += self.handle.read()
        if "\n" not in self.pending:
            return []
        complete: str
        complete, self.pending = self.pending.rsplit("\n", 1)
        return [json.loads(line) for line in complete.split("\n") if line]

    def close(self) -> None:
        self.handle.close()
