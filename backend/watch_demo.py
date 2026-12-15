"""Local presentation receiver using the browser's wire protocol."""

import asyncio
import getpass
import json

import httpx
import websockets


async def watch(token: str) -> None:
    async with websockets.connect(
        "ws://127.0.0.1:8000/ws/alerts", origin="http://localhost:5173", proxy=None
    ) as socket:
        await socket.send(token)
        print(json.loads(await socket.recv()))
        print(json.loads(await socket.recv()))


def main():
    with httpx.Client(trust_env=False) as client:
        response = client.post(
            "http://127.0.0.1:8000/auth/login",
            json={"email": input("Email: ").strip(), "password": getpass.getpass()},
        )
        if response.status_code != 200:
            raise SystemExit("Login failed")
        asyncio.run(watch(response.json()["access_token"]))


if __name__ == "__main__":
    main()
