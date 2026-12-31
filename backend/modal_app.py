"""Deploy with python -m modal deploy modal_app.py from backend/."""

import os
from pathlib import Path

import modal

app = modal.App("vietreceipt")
origin = "https://vietreceipt-deploy.vercel.app"
root = Path(__file__).resolve().parent
engine_image = web_image = None
if modal.is_local():
    runtime = Path(os.environ["VIETRECEIPT_RUNTIME"]).resolve()
    web_image = (
        modal.Image.debian_slim(python_version="3.11")
        .pip_install(
            "fastapi==0.168.3", "python-multipart==0.0.37", "psycopg[binary]==3.3.4",
            "pyyaml==6.0.2", "pillow==10.4.0", "openpyxl==3.1.5",
        )
        .add_local_file(root / "gateway.py", "/root/gateway.py")
        .add_local_dir(root / "src", "/root/src", ignore=["**/__pycache__/**", "**/*.pyc"])
        .add_local_file(root / "configs/config.yaml", "/root/configs/config.yaml")
    )
    engine_image = (
        modal.Image.from_registry("python:3.11-slim-bookworm")
        .workdir("/app")
        .env(
            {
                "PYTHONUTF8": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "UV_HTTP_TIMEOUT": "600",
                "UV_LINK_MODE": "copy",
                "UV_NO_CACHE": "1",
                "VIETRECEIPT_CPUS": "4",
                "VIETRECEIPT_FOOTER_SCAN": os.getenv("VIETRECEIPT_FOOTER_SCAN", "full"),
                "VIETRECEIPT_FOOTER_DETECTOR": os.getenv("VIETRECEIPT_FOOTER_DETECTOR", "server"),
            }
        )
        .apt_install(
            "tesseract-ocr",
            "tesseract-ocr-vie",
            "tesseract-ocr-eng",
            "libgl1",
            "libglib2.0-0",
            "libgomp1",
        )
        .pip_install("uv==0.14.0")
        .add_local_file(root / "requirements.txt", "/app/requirements.txt", copy=True)
        .add_local_file(root / "paddle-cpu.txt", "/app/paddle-cpu.txt", copy=True)
        .run_commands(
            "uv pip install --system --index-url https://download.pytorch.org/whl/cpu --no-deps torch==2.5.1+cpu torchvision==0.20.1+cpu",
            "uv pip install --system -r requirements.txt && uv pip check --system",
            "uv pip install --target .kie5 transformers==5.3.0 tokenizers==0.22.2 safetensors==0.8.0 numpy==1.26.4",
            "uv venv .paddle && uv pip install --python .paddle/bin/python -r paddle-cpu.txt paddleocr==3.7.0 'paddlex[ocr-core]==3.7.2' numpy==2.2.6 Pillow==10.2.0 rapidfuzz==3.14.5 pyyaml && uv pip check --python .paddle/bin/python",
        )
        .add_local_file(
            runtime / "deploy/vie.traineddata",
            "/usr/share/tesseract-ocr/5/tessdata/vie.traineddata",
            copy=True,
        )
        .add_local_dir(runtime / "models", "/app/models", copy=True)
        .add_local_file(root / "fix_paths.py", "/app/fix_paths.py", copy=True)
        .run_commands("python /app/fix_paths.py")
        .add_local_dir(
            root / "src", "/app/src", ignore=["**/__pycache__/**", "**/*.pyc"]
        )
        .add_local_file(root / "configs/config.yaml", "/app/configs/config.yaml")
    )


@app.function(
    image=engine_image,
    cpu=4,
    memory=8192,
    max_containers=1,
    min_containers=0,
    scaledown_window=20,
    timeout=130,
    retries=0,
)
def recognize(data: bytes, filename: str):
    # The model cache lives for this container only. One invoice at a time.
    import sys

    sys.path.insert(0, "/app")
    from src.pipeline import Pipeline
    from src.web_result import response

    global _pipeline
    if "_pipeline" not in globals():
        pipeline = Pipeline()
        pipeline.preload()
        _pipeline = pipeline
    result = _pipeline.predict(data, filename)
    return response(result) if "transform" in result else None


@app.function(
    image=web_image,
    env={"WEB_ORIGIN": origin, "VIETRECEIPT_REVISION": os.getenv("GITHUB_SHA", "")},
    secrets=[
        modal.Secret.from_name("vietreceipt-access", required_keys=["OCR_ACCESS_CODE"])
    ],
    min_containers=0,
    max_containers=1,
    scaledown_window=10,
    timeout=290,
    memory=512,
)
@modal.concurrent(max_inputs=6)
@modal.asgi_app()
def web():
    import asyncio

    from fastapi import HTTPException, UploadFile
    from gateway import create_app

    slots = asyncio.Semaphore(2)

    async def predict(file: UploadFile):
        if slots.locked():
            raise HTTPException(503, "Busy", headers={"Retry-After": "10"})
        async with slots:
            data = await file.read(30 * 1024**2 + 1)
            if len(data) > 30 * 1024**2:
                raise HTTPException(413, "File too large")
            if not data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
                raise HTTPException(422, "Invalid image")
            try:
                result = await asyncio.wait_for(recognize.remote.aio(data, (file.filename or "receipt.jpg")[:255]), timeout=135)
            except TimeoutError:
                raise HTTPException(504, "Timeout") from None
            except Exception:  # noqa: BLE001 - keep worker exceptions private
                raise HTTPException(503, "OCR unavailable") from None
            if result is None:
                raise HTTPException(422, "Invalid image")
            return result

    return create_app(predict)


@app.function(image=web_image, secrets=[modal.Secret.from_name(
    "vietreceipt-access", required_keys=["OCR_ACCESS_CODE"]
)])
def verify_database():
    """Preflight the production gateway's database before switching web versions."""
    from src.receipt_api import configured_store

    store = configured_store()
    if store is None:
        raise RuntimeError("Configure VIETRECEIPT_DATABASE_URL in vietreceipt-access")
    store.list(1, 0)
