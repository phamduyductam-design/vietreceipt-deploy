import json
import sys
import traceback
from functools import lru_cache
from .config import CPUS, path

sys.path[:0] = [
    str(path("kie_packages")),
    str(path("kie")),
    str(path("header") / "pp-layout-adapter"),
    str(path("header") / "checkpoint-ocr"),
    str(path("header_ocr").parents[1] / "source-goc"),
]
from run_header_kie import HeaderKIE
from kie_model import ocr_words


@lru_cache
def kie():
    import transformers

    if transformers.__version__ != "5.3.0":
        raise RuntimeError("KIE cần transformers 5.3.0 tại " + str(path("kie_packages")))
    model = HeaderKIE(device=sys.argv[1])
    model.torch.set_num_threads(min(CPUS, 2))
    return model


@lru_cache
def layout():
    from pipeline import LayoutPipeline

    return LayoutPipeline(external_ocr=True, model_path=path("layout"))


@lru_cache
def recognizer():
    from checkpoint_ocr import CheckpointRecognizer

    return CheckpointRecognizer(path("header_ocr"), crop_padding_ratio=0.2)


def header_document(blocks):
    evidence = {"pages": [dict(page_index=0, evidence=dict(blocks=blocks))]}
    links = dict(
        blocks=[
            dict(
                page_index=0,
                block_id=block["block_id"],
                status="ASSIGNED",
                matches=[{"label": "header"}],
            )
            for block in blocks
        ]
    )
    document = ocr_words(evidence, links)
    if not document["words"]:
        raise ValueError("Header không có token")
    return document


def dispatch(action, **args):
    if action == "ready":
        kie()
        return True
    if action == "layout":
        return layout().predict(
            args["image"], ocr_lines=args["lines"], ocr_provenance={"engine": args["engine"]}
        )[0]
    if action == "predict":
        return kie().predict(args["document"])
    if action == "header":
        blocks = args["blocks"]
        original = [dict(b) for b in blocks]
        changes = []
        if (path("header_ocr") / "checkpoint.pth").is_file():
            from PIL import Image
            from checkpoint_ocr import crop_polygon

            rec = recognizer()
            with Image.open(args["image"]) as page:
                for block in blocks:
                    try:
                        crop = crop_polygon(page, block["polygon"])
                    except ValueError:
                        # An unreadable crop must not discard other Header fields.
                        changes.append(dict(
                            block_id=block["block_id"], previous=block["text"],
                            text=block["text"], reason="INVALID_CROP_READER_TEXT_KEPT",
                        ))
                        continue
                    reading = rec.recognize_crop(crop)
                    changes.append(
                        dict(block_id=block["block_id"], previous=block["text"], **reading)
                    )
                    block["text"] = reading["text"]
        document = header_document(blocks)
        prediction = kie().predict(document)
        payload = dict(document=document, changes=changes, prediction=prediction)
        if changes:
            try:
                from .header88.runtime import enhance
                with Image.open(args["image"]) as page:
                    updated, info = enhance(page.convert("RGB"), header_document(original), prediction, rec)
                payload.update(prediction=updated, header88=info)
            except Exception:
                traceback.print_exc()
                payload["header88"] = {"fallback": True}
        return payload
    if action == "header_reader":
        document = header_document(args["blocks"])
        return dict(document=document, prediction=kie().predict(document))
    if action == "reread":
        from pathlib import Path

        root = path("footer")
        sys.path.insert(0, str(root))
        import footer_vietocr as fv

        fv.BASE = path("header_ocr")
        image = Path(args["image"])
        return fv.reread_footer(
            image, args["lines"], image.parent, args["footer"], mode=args["mode"]
        )
    if action == "stats":
        import torch

        return dict(
            cuda_peak=torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None
        )
    raise ValueError(action)


if __name__ == "__main__":
    pipe = sys.stdout
    sys.stdout = sys.stderr
    try:
        if (path("header_ocr") / "checkpoint.pth").is_file():
            recognizer()
        kie()
    except Exception:
        traceback.print_exc()  # Keep independent worker actions available.
    for line in sys.stdin:
        try:
            out = json.dumps({"result": dispatch(**json.loads(line))}, allow_nan=False)
        except Exception as exc:
            traceback.print_exc()
            out = json.dumps({"error": f"{type(exc).__name__}: {exc}"})
        print(out, file=pipe, flush=True)
