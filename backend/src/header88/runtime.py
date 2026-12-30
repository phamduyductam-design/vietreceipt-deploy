"""Apply the Header-only refinement stages without reloading the shared OCR."""
import json
from functools import lru_cache
from . import header_v86, header_v87_trial, header_v88, header_v88_ocr


@lru_cache(maxsize=1)
def lexicon():
    file = header_v88_ocr.WEIGHTS / "lexicon.json"
    if file.is_file():
        return json.loads(file.read_text("utf-8-sig"))
    return {"seller_name": {}, "seller_address": {}}


def enhance(page, document, prediction, base):
    header_v88_ocr.configure(base)
    index = lexicon()
    adjusted = header_v86.apply(prediction, index, {})
    adjusted = header_v87_trial.apply(adjusted, document, index)
    result = header_v88.predict(page, document, adjusted, index)
    review = [
        k for k, cell in result["fields"].items()
        if cell.get("normalized_value") != prediction["fields"][k].get("normalized_value")
    ]
    return result, dict(review=review, lexicon=bool(index["seller_address"]),
                        seller_ft=header_v88_ocr.readers()[0] is not base)
