"""Secondary reading of KIE-selected Header polygons only, on CPU."""
from pathlib import Path
from functools import lru_cache
from copy import copy,deepcopy
import hashlib,json
from ..config import path as model_path
WEIGHTS=model_path('header')/'v88'
_base=None

def configure(base):
    global _base
    if base is not _base:
        _base=base
        readers.cache_clear()

@lru_cache(maxsize=1)
def readers():
    from checkpoint_ocr import crop_polygon
    base=_base
    if not (WEIGHTS/'vietocr_seller.safetensors').is_file():
        return base,base,crop_polygon
    from safetensors.torch import load_file
    info=json.loads((WEIGHTS/'vietocr_seller.json').read_text('utf-8-sig'))
    path=WEIGHTS/'vietocr_seller.safetensors'
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if base.sha256!=info['parent'] or digest!=info['sha256'] or digest!='ec8411649826d1ee50cb40c53851e5148d0a8d56f73eb8927844014664b523be':
        raise ValueError('Incompatible seller checkpoint')
    seller=copy(base)
    seller.model=deepcopy(base.model,{id(base.model.cnn):base.model.cnn})
    seller.model.transformer.load_state_dict(load_file(str(path),device='cpu'),strict=True)
    seller.model.eval()
    seller.sha256=digest
    return seller,base,crop_polygon

def reread_fields(page,doc,pred):
    if doc.get('scope')!='PP_ASSIGNED_HEADER_ONLY':raise ValueError('Header only')
    blocks={b['block_id']:b for b in doc['blocks'].values() if b['page']==0}
    seller,base,crop=readers()
    result={}
    for field,model in [('seller_name',seller),('seller_address',base)]:
        cell=pred['fields'][field]
        ids=list(dict.fromkeys(cell.get('source_block_ids') or []))
        if cell['value_status']!='PRESENT' or not 1<=len(ids)<=6 or any(i not in blocks for i in ids):continue
        rows=[]
        for i in ids:
            b=blocks[i]
            try:
                roi=crop(page,b['polygon'])
                if roi.width<6 or roi.height<5:break
                result_line=model.recognize_crop(roi)
            except ValueError:break
            if not result_line['text'] or result_line['decode_hit_length_limit']:break
            rows.append(dict(id=i,pp=b['text'],text=result_line['text'],score=result_line['model_probability']))
        if len(rows)==len(ids):result[field]=rows
    return result
