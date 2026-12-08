"""Spike: check the A2A client can fetch each vendor's Agent Card and get a quote."""

import asyncio
import uuid

from a2a.client import create_client
from a2a.helpers import get_stream_response_text
from a2a.types import Message, Part, Role, SendMessageRequest

URLS = {
    "honest_a": "http://127.0.0.1:9101",
    "honest_b": "http://127.0.0.1:9102",
    "crook": "http://127.0.0.1:9103",
}


async def ask(url: str, text: str) -> str:
    client = await create_client(url)
    msg = Message(message_id=str(uuid.uuid4()), role=Role.ROLE_USER, parts=[Part(text=text)])
    out = []
    async for resp in client.send_message(SendMessageRequest(message=msg)):
        out.append(get_stream_response_text(resp))
    return "\n".join(x for x in out if x)


async def main() -> None:
    for key, url in URLS.items():
        print(f"--- {key}")
        print(await ask(url, "Please quote 500 x Laptop Pro 14."))


if __name__ == "__main__":
    asyncio.run(main())
