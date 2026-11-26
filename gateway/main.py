from fastapi import FastAPI

app = FastAPI(title="Agent Control Plane Gateway")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "healthy", "service": "gateway"}
