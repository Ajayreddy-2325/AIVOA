"""In-memory event channels for live runs and Last-Event-ID replay."""

import asyncio
from dataclasses import dataclass, field
from typing import Any, AsyncIterator


@dataclass
class RunChannel:
    run_id: str
    events: list[dict[str, Any]] = field(default_factory=list)
    condition: asyncio.Condition = field(default_factory=asyncio.Condition)
    finished: bool = False

    async def publish(self, name: str, data: dict[str, Any]) -> None:
        async with self.condition:
            seq = len(self.events) + 1
            payload = {**data, "seq": seq}
            self.events.append({"id": seq, "event": name, "data": payload})
            self.condition.notify_all()

    async def finish(self) -> None:
        async with self.condition:
            self.finished = True
            self.condition.notify_all()

    async def stream(self, after_id: int = 0, heartbeat_seconds: float = 15.0) -> AsyncIterator[dict[str, Any] | None]:
        cursor = max(after_id, 0)
        while True:
            event: dict[str, Any] | None = None
            heartbeat = False
            async with self.condition:
                pending = next((item for item in self.events if item["id"] > cursor), None)
                if pending:
                    event = pending
                elif self.finished:
                    return
                else:
                    try:
                        await asyncio.wait_for(self.condition.wait(), timeout=heartbeat_seconds)
                    except TimeoutError:
                        heartbeat = True
            if heartbeat:
                yield None
                continue
            if event is None:
                continue
            cursor = event["id"]
            yield event


channels: dict[str, RunChannel] = {}


def get_channel(run_id: str) -> RunChannel | None:
    return channels.get(run_id)


def register_channel(channel: RunChannel) -> None:
    channels[channel.run_id] = channel


def restored_channel(run_id: str, events: list[dict[str, Any]]) -> RunChannel:
    channel = RunChannel(run_id=run_id, events=events, finished=True)
    return channel


def format_sse(event: dict[str, Any] | None) -> str:
    if event is None:
        return ": keep-alive\n\n"
    import json

    return f"id: {event['id']}\nevent: {event['event']}\ndata: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
