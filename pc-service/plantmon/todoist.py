"""Todoist tasks (API v1), without duplicates."""

import logging
import os
import re
import time
from difflib import SequenceMatcher

import aiohttp

log = logging.getLogger(__name__)
API = "https://api.todoist.com/api/v1"


def normalize(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def similar(a: str, b: str) -> bool:
    a, b = normalize(a), normalize(b)
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.8


class TodoistClient:
    def __init__(self):
        self.token = os.environ.get("TODOIST_API_TOKEN")

    async def _request(self, method, path, **kwargs):
        if not self.token:
            raise RuntimeError("TODOIST_API_TOKEN is not set")
        async with aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=aiohttp.ClientTimeout(total=30)) as session:
            async with session.request(method, API + path, **kwargs) as response:
                response.raise_for_status()
                return await response.json() if response.status != 204 else None

    async def list_open(self) -> dict[str, str]:
        """{task id: content} for every open task in the account."""
        tasks, cursor = {}, None
        while True:
            params = {"limit": "200"} | ({"cursor": cursor} if cursor else {})
            page = await self._request("GET", "/tasks", params=params)
            tasks |= {t["id"]: t["content"] for t in page["results"]}
            cursor = page.get("next_cursor")
            if not cursor:
                return tasks

    async def create(self, content: str, description: str = "") -> str:
        """Create a task in the Inbox (the default without a project_id)."""
        return (await self._request("POST", "/tasks", json={"content": content, "description": description}))["id"]

    async def close(self, task_id: str) -> None:
        await self._request("POST", f"/tasks/{task_id}/close")


class TaskManager:
    """Creates and closes tasks. Dry run: records pretend tasks in the dry-run database."""

    def __init__(self, db, client, dry_run: bool):
        self.db, self.client, self.dry_run = db, client, dry_run

    async def _open(self) -> dict[str, str]:
        if self.dry_run:
            open_ = dict(self.db.open_tasks())
            return open_ | (await self.client.list_open() if self.client.token else {})
        open_ = await self.client.list_open()
        for id_, _ in self.db.open_tasks():
            if id_ not in open_:
                self.db.close_task(id_, time.time(), "user")
        return open_

    async def ensure(self, key: str, content: str, quiet_hours: float = 0,
                     fuzzy: bool = False, description: str = "") -> bool:
        """Create the task unless one like it is open. Returns True if it was created."""
        same = similar if fuzzy else (lambda a, b: normalize(a) == normalize(b))
        if any(same(content, other) for other in (await self._open()).values()):
            return False
        closed = self.db.last_user_close(key)
        if closed and time.time() - closed < quiet_hours * 3600:
            return False
        if self.dry_run:
            log.info("DRY RUN: would create Todoist task %r (%s)", content,
                     description or "no description")
            id_ = f"dry-{time.time_ns()}"
        else:
            id_ = await self.client.create(content, description)
            log.info("Created Todoist task %r", content)
        self.db.add_task(id_, key, content, time.time())
        return True

    async def resolve(self, key: str) -> None:
        """Close the open task(s) this service created under key."""
        if not self.db.open_tasks(key):
            return
        still_open = await self._open()
        for id_, content in self.db.open_tasks(key):
            if self.dry_run:
                log.info("DRY RUN: would close Todoist task %r", content)
            elif id_ in still_open:
                await self.client.close(id_)
                log.info("Closed Todoist task %r", content)
            self.db.close_task(id_, time.time(), "service")
