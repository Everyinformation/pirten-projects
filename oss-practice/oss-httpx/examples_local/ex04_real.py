"""一个使用 HTTPX 封装小型任务服务客户端的本地应用示例。"""

import json
from collections.abc import Callable

import httpx


def build_task_api() -> tuple[httpx.MockTransport, list[dict[str, object]]]:
    """构造一个有少量状态的本地 API，避免示例访问网络。"""
    tasks: list[dict[str, object]] = [
        {"id": 1, "title": "backup", "status": "open"},
        {"id": 2, "title": "report", "status": "done"},
    ]

    def handle_request(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/tasks":
            status = request.url.params.get("status")
            items = [task for task in tasks if status is None or task["status"] == status]
            return httpx.Response(200, json={"items": items})

        if request.method == "POST" and request.url.path == "/v1/tasks":
            payload = json.loads(request.content)
            task = {"id": len(tasks) + 1, "title": payload["title"], "status": "open"}
            tasks.append(task)
            return httpx.Response(201, json=task)

        return httpx.Response(404, json={"detail": "not found"})

    return httpx.MockTransport(handle_request), tasks


class TaskService:
    def __init__(
        self,
        transport: httpx.BaseTransport,
        on_response: Callable[[httpx.Response], None],
    ) -> None:
        self.client = httpx.Client(
            base_url="https://api.example.test/v1/",
            headers={"Accept": "application/json"},
            timeout=httpx.Timeout(5.0),
            event_hooks={"response": [on_response]},
            transport=transport,
        )

    def list_tasks(self, status: str) -> list[dict[str, object]]:
        response = self.client.get("tasks", params={"status": status})
        response.raise_for_status()
        return response.json()["items"]

    def create_task(self, title: str) -> dict[str, object]:
        response = self.client.post("tasks", json={"title": title})
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        self.client.close()


def main() -> None:
    request_log: list[str] = []

    def log_response(response: httpx.Response) -> None:
        request_log.append(
            f"{response.request.method} {response.request.url} -> {response.status_code}"
        )

    transport, _ = build_task_api()
    service = TaskService(transport, log_response)
    try:
        print("open tasks:", service.list_tasks("open"))
        print("created task:", service.create_task("rotate logs"))
        print("open tasks after create:", service.list_tasks("open"))
    finally:
        service.close()

    print("request log:", request_log)


if __name__ == "__main__":
    main()
