"""HTTP layer: a thin FastAPI wrapper around app.operations.

Run locally with:  uvicorn app.main:app --reload
Interactive docs:  http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.operations import OPERATIONS, describe

MAX_TEXT_LENGTH = 10_000

app = FastAPI(title="String operations API", version="0.1.0")


class TransformRequest(BaseModel):
    operation: str = Field(..., examples=["reverse"])
    text: str = Field(..., max_length=MAX_TEXT_LENGTH, examples=["hello world"])


class TransformResponse(BaseModel):
    operation: str
    input: str
    result: str


class OperationInfo(BaseModel):
    name: str
    description: str


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness/readiness check for Docker and Kubernetes probes."""
    return {"status": "ok"}


@app.get("/operations", response_model=list[OperationInfo])
def list_operations() -> list[OperationInfo]:
    return [OperationInfo(name=name, description=describe(name)) for name in sorted(OPERATIONS)]


@app.post("/transform", response_model=TransformResponse)
def transform(request: TransformRequest) -> TransformResponse:
    func = OPERATIONS.get(request.operation)
    if func is None:
        raise HTTPException(
            status_code=400,
            detail={
                "error": f"Unknown operation '{request.operation}'",
                "available": sorted(OPERATIONS),
            },
        )
    return TransformResponse(
        operation=request.operation,
        input=request.text,
        result=func(request.text),
    )
