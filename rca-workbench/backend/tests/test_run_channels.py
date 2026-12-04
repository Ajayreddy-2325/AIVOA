"""Event channel replay tests without a database or Groq calls."""

import asyncio

from app.api.run_channels import RunChannel, format_sse, restored_channel


def test_run_channel_replays_only_events_after_last_event_id() -> None:
    async def scenario() -> list[dict[str, object] | None]:
        channel = RunChannel("run-1")
        await channel.publish("run_started", {"run_id": "run-1"})
        await channel.publish("node_start", {"node": "ingest"})
        await channel.publish("run_complete", {"run_id": "run-1"})
        await channel.finish()
        return [event async for event in channel.stream(after_id=1)]

    events = asyncio.run(scenario())
    assert [event["id"] for event in events if event] == [2, 3]
    assert [event["event"] for event in events if event] == ["node_start", "run_complete"]


def test_completed_channel_can_be_restored_and_formatted_as_sse() -> None:
    channel = restored_channel("run-2", [{"id": 4, "event": "run_complete", "data": {"seq": 4}}])
    event = asyncio.run(channel.stream(after_id=3).__anext__())
    assert event is not None
    assert format_sse(event) == 'id: 4\nevent: run_complete\ndata: {"seq": 4}\n\n'
