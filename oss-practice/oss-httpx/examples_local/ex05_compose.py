"""把 HTTPX 与 Python 标准库组合起来处理本地 API 数据。"""

import csv
from dataclasses import asdict, dataclass
from io import StringIO
from urllib.parse import urlparse

import httpx


@dataclass(frozen=True)
class Task:
    task_id: int
    title: str
    status: str


def handle_request(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "items": [
                {"task_id": 1, "title": "backup", "status": "open"},
                {"task_id": 2, "title": "report", "status": "done"},
            ]
        },
    )


def to_csv(tasks: list[Task]) -> str:
    output = StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["task_id", "title", "status"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(asdict(task) for task in tasks)
    return output.getvalue()


def main() -> None:
    with httpx.Client(
        transport=httpx.MockTransport(handle_request),
        base_url="https://api.example.test/v1/",
    ) as client:
        response = client.get("tasks", params={"format": "json"})
        response.raise_for_status()
        tasks = [Task(**item) for item in response.json()["items"]]

    parsed_url = urlparse(str(response.url))
    print("host:", parsed_url.netloc)
    print("task count:", len(tasks))
    print("csv:")
    print(to_csv(tasks), end="")


if __name__ == "__main__":
    main()
