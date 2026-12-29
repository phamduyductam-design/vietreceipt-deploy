from .config import path, CFG


def missing():
    kie = path("kie") / "header/kie/models"
    table = path("table")
    footer = path("footer")
    groups = {
        "reader": [path("header") / "pipeline/schemas/ocr-result.schema.json"],
        "layout": [
            path("layout") / f
            for f in ("model.safetensors", "config.json", "preprocessor_config.json")
        ],
        "header_ocr": [
            path("header_ocr") / f
            for f in ("checkpoint.pth", "checkpoint.json", "base.yml", "vgg-seq2seq.yml")
        ],
        "header_kie": [
            path("kie") / "run_header_kie.py",
            kie / "pretrained/model.safetensors",
            kie / "pretrained/config.json",
            kie / "pretrained/tokenizer.json",
            kie / "header-v10-legal-20261205-r3/sequence.safetensors",
            kie / "header-lilt-vietnamese-expansion-20261220/adaptation.safetensors",
            kie / "header-lilt-vietnamese-expansion-20261220/adaptation.json",
        ],
        "table": [
            table / "table_ocr/pipeline.py",
            table / "table_ocr/runs/official_to_table/best.pth",
            table / "models/finetuned/tatr/best_model/config.json",
            table / "models/finetuned/tatr/best_model/preprocessor_config.json",
            table / "models/finetuned/tatr/best_model/model.safetensors",
            table / "models/text_detection/ch_PP-OCRv4_det_infer.onnx",
        ],
        "footer_kie": [
            footer / "footer_kie.py",
            footer / "bundles/footer_classifier/model_v2.json",
        ],
        "footer_ocr": [path("footer_python")],
    }
    if CFG["footer_ocr_mode"] == "tuned":
        groups["footer_tuned"] = [
            footer / "bundles/footer_vietocr" / f
            for f in ("decoder.pth", "decoder.json", "numeric-decoder.pth", "numeric-decoder.json")
        ]
    for key, root, names in [
        ("reader", path("reader_models"), [CFG["reader_det"], CFG["reader_rec"]]),
        (
            "footer_ocr",
            path("footer_models"),
            ["PP-OCRv5_server_det", "latin_PP-OCRv5_mobile_rec"],
        ),
    ]:
        for name in names:
            files = ["inference.yml", "inference.pdiparams"]
            if not (root / name / "inference.pdmodel").exists():
                files.append("inference.json")
            groups[key].extend(root / name / f for f in files)
    return {
        k: [str(f) for f in v if not f.is_file()]
        for k, v in groups.items()
        if any(not f.is_file() for f in v)
    }
