"""A2A task store on Firestore, so the Visa Desk's tasks (a buyer waiting in INPUT_REQUIRED for a
human) survive Cloud Run instance replacement and redeploys, like the SQLite task store does locally.

Each task is stored whole (the protobuf, serialized) under <prefix>a2a_tasks/<owner>|<task id>,
with its owner, context and state as plain fields. list() reuses the SDK's in-memory
implementation for filtering and paging, over the owner's tasks loaded from Firestore.
"""

from __future__ import annotations

import asyncio
from urllib.parse import quote

from google.cloud import firestore

from a2a.server.context import ServerCallContext
from a2a.server.owner_resolver import OwnerResolver, resolve_user_scope
from a2a.server.tasks.inmemory_task_store import _InMemoryTaskStoreImpl
from a2a.server.tasks.task_store import TaskStore
from a2a.types.a2a_pb2 import ListTasksRequest, ListTasksResponse, Task


class FirestoreTaskStore(TaskStore):
    def __init__(self, client: firestore.Client, collection: str = "ab_a2a_tasks",
                 owner_resolver: OwnerResolver = resolve_user_scope) -> None:
        self._coll = client.collection(collection)
        self._owner = owner_resolver

    def _ref(self, owner: str, task_id: str):
        return self._coll.document(quote(f"{owner}|{task_id}", safe=""))

    async def save(self, task: Task, context: ServerCallContext) -> None:
        owner = self._owner(context)
        row = {"owner": owner, "task_id": task.id, "context_id": task.context_id,
               "state": int(task.status.state), "data": task.SerializeToString()}
        await asyncio.to_thread(self._ref(owner, task.id).set, row)

    async def get(self, task_id: str, context: ServerCallContext) -> Task | None:
        snap = await asyncio.to_thread(self._ref(self._owner(context), task_id).get)
        return Task.FromString(snap.to_dict()["data"]) if snap.exists else None

    async def delete(self, task_id: str, context: ServerCallContext) -> None:
        await asyncio.to_thread(self._ref(self._owner(context), task_id).delete)

    async def list(self, params: ListTasksRequest, context: ServerCallContext) -> ListTasksResponse:
        owner = self._owner(context)
        q = self._coll.where(filter=firestore.FieldFilter("owner", "==", owner))
        docs = await asyncio.to_thread(lambda: list(q.stream()))
        mem = _InMemoryTaskStoreImpl(owner_resolver=lambda _ctx: owner)
        mem.tasks[owner] = {d.to_dict()["task_id"]: Task.FromString(d.to_dict()["data"]) for d in docs}
        return await mem.list(params, context)
