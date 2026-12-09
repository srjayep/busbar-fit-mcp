"""Local FastAPI review workspace."""

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from busbar_mcp.review.service import Conflict, Inputs, ReviewService

app = FastAPI(title="Busbar shipment review")


@lru_cache(maxsize=1)
def service():
    return ReviewService(os.getenv("BUSBAR_REVIEW_DB", "busbar-reviews.sqlite3"))


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inputs: Inputs = Field(default_factory=Inputs)
    note: str = Field(default="", max_length=2000)
    version: int | None = None
    action: str = "update"


@app.exception_handler(Conflict)
@app.exception_handler(ValueError)
@app.exception_handler(LookupError)
async def handle_error(request: Request, error: Exception):
    status = 409 if isinstance(error, Conflict) else 404 if isinstance(error, LookupError) else 422
    # Do not echo invalid request values back into responses.
    return JSONResponse({"detail": str(error) if not hasattr(error, "errors") else "Invalid review input."},
                        status_code=status)


@app.exception_handler(RequestValidationError)
async def handle_validation(request: Request, error: RequestValidationError):
    return JSONResponse({"detail": "Invalid review input."}, status_code=422)


@app.get("/", include_in_schema=False)
def workspace():
    return FileResponse(Path(__file__).with_name("workspace.html"))


@app.post("/cases", status_code=201)
def create(request: ReviewRequest):
    if request.action != "update":
        raise HTTPException(422, "New cases start with update.")
    return service().write(inputs=request.inputs.model_dump(exclude_unset=True), note=request.note)


@app.get("/cases/{case_id}")
def read(case_id: str):
    return service().get(case_id)


@app.post("/cases/{case_id}")
def advance(case_id: str, request: ReviewRequest):
    return service().write(case_id=case_id, version=request.version, action=request.action,
                           inputs=request.inputs.model_dump(exclude_unset=True), note=request.note)
