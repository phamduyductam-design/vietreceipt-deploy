"""Public HTTP entry point. The internal Streamlit routes stay private."""

from inspect import iscoroutinefunction
import os
import secrets
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from src.receipt_api import mount_history, save_prediction

code = os.environ.get("OCR_ACCESS_CODE", "").encode("utf8")
origin = os.environ.get("WEB_ORIGIN", "").rstrip("/")
host = urlsplit(origin)
local = host.hostname in {"localhost", "127.0.0.1"} and host.scheme == "http"
if (
    not host.hostname
    or (host.scheme != "https" and not local)
    or host.path
    or host.query
    or host.fragment
    or host.username
):
    raise RuntimeError("Set WEB_ORIGIN to the exact HTTPS origin of the frontend")
if len(code) < 13 or not code.isascii() or any(c <= 32 or c >= 127 for c in code):
    raise RuntimeError(
        "Set OCR_ACCESS_CODE to at least 13 printable ASCII characters without spaces"
    )


def create_app(predict, lifespan=None):
    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def gate(request, call_next):
        path = request.url.path
        upload = path in ("/predict", "/predict-batch")
        if upload or path == "/receipts" or path.startswith("/receipts/"):
            supplied = request.headers.get("authorization", "").encode("utf8")
            if not secrets.compare_digest(supplied, b"Bearer " + code):
                return JSONResponse(
                    {"detail": "Unauthorized"}, status_code=401,
                    headers={"Cache-Control": "no-store"},
                )
        if upload or (request.method == "PATCH" and path.startswith("/receipts/")):
            maximum = {"/predict": 31, "/predict-batch": 61}.get(path, 1) * 1024**2
            length = request.headers.get("content-length", "")
            if not length.isascii() or not length.isdecimal() or len(length) > 12 or int(length) > maximum:
                return JSONResponse(
                    {"detail": "Missing or excessive payload length"}, status_code=413
                )
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin],
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )

    @app.get("/health")
    def health():
        revision = os.getenv("VIETRECEIPT_REVISION", "")
        if len(revision) == 40 and all(c in "0123456789abcdef" for c in revision):
            return {"ready": True, "revision": revision}
        return {"ready": True}

    @app.post("/predict")
    async def predict_and_save(file: UploadFile):
        if iscoroutinefunction(predict):
            result = await predict(file)
        else:
            result = await run_in_threadpool(predict, file)
        return await run_in_threadpool(save_prediction, result)

    @app.post("/predict-batch")
    async def batch(files: list[UploadFile]):
        if not 1 <= len(files) <= 2:
            raise HTTPException(422, "Expected one or two images per batch")
        results = []
        for file in files:
            try:
                result = await predict_and_save(file)
                results.append({"filename": file.filename, "status": 200, "result": result})
            except HTTPException as exc:
                results.append({"filename": file.filename, "status": exc.status_code})
        return {"results": results}

    mount_history(app)
    return app
