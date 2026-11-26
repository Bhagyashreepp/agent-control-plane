from fastapi import FastAPI

from gateway.tools import github_read_issue

app = FastAPI(title="Mock Tool Server")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.post("/github.read_issue")
def read_issue(args: dict[str, object]) -> dict[str, object]:
    return github_read_issue(args)
