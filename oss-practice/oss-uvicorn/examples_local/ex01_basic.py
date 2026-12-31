"""The smallest useful Uvicorn ASGI application."""

import uvicorn


async def app(scope, receive, send):
    """Return a plain-text response for an HTTP request."""
    assert scope["type"] == "http"

    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"text/plain; charset=utf-8")],
        }
    )
    await send(
        {
            "type": "http.response.body",
            "body": b"Hello from the basic Uvicorn example!\n",
        }
    )


if __name__ == "__main__":
    uvicorn.run(app)
