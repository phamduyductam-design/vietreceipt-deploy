"""Conservative OCR consensus after Header KIE. No test labels or receipt IDs."""
from copy import deepcopy
from difflib import SequenceMatcher
import re
from .header_v86 import key,nums,norm,candidates
from .header_v88_ocr import reread_fields

def clean_read(field,rows):
    text=' '.join(r['text'].strip() for r in rows)
    if field=='seller_address':
        # A clear address label followed by a separator is sufficient even
        # when the first OCR dropped a letter. Keep unlabeled prefixes intact.
        text=re.sub(r'^\s*(?:[ĐD]C|Địa chỉ|Dia chi|Address)\s*[:：]\s*(?=\S)', '',text,flags=re.I)
        if re.match(r'^\s*(?:dc|dia chi)\b',norm(rows[0]['pp'])):
            text=re.sub(r'^\s*(?:[ĐD][cC0eE]|Địa chỉ|Dia chi)\s*[.:;-]?\s+(?=\S)', '',text,flags=re.I)
    return text.strip()

def choose(raw,field,rows,index):
    alt=clean_read(field,rows)
    score=min(r.get('score') or 0 for r in rows)
    a,b=key(raw),key(alt)
    isaddr=field=='seller_address'
    if not a or not b or score<.74 or nums(raw)!=nums(alt) or raw.casefold()==alt.casefold():return
    if re.search(r'[@]|https?://|\b(?:tel|hotline|fax|mst)\b',alt,re.I):return
    similarity=SequenceMatcher(None,a,b,autojunk=False).ratio()
    # Do not replace an already attested spelling or a different branch.
    known=index[field].get(a)
    if known and (raw.casefold()==known[0].casefold() or a!=b):return
    if similarity < (.80 if isaddr else .68):return
    choices=sorted(candidates(alt,field,index),reverse=True)
    if choices:
        ratio,k,target,n,v=choices[0]
        if len(choices)>1 and ratio-choices[1][0]<.065:return
        if k==b and n>=4 and v>=3 and len(k)>=(12 if isaddr else 6):
            # Use TRAIN spelling only when a reread supports every base letter.
            if a==b and alt.casefold()!=target.casefold():return
            if len(target.split())==1 and field=='seller_address':return
            if target.casefold()!=raw.casefold() and nums(raw)==nums(target):
                return target,'train_consensus'
    if not isaddr or len(a)<14 or score<.91 or similarity<.89 or known:return
    # Without a dictionary, restore omitted vowels only. No digit edits.
    if len(raw.split())!=len(alt.split()) or len(b)<=len(a):return
    for u,w in zip(raw.split(),alt.split()):
        if key(u)==key(w) and u.casefold()!=w.casefold():return
        for op,i,j,x,y in SequenceMatcher(None,key(u),key(w),autojunk=False).get_opcodes():
            if op=='equal':continue
            if op!='insert' or not re.fullmatch('[aeiouy]{1,2}',key(w)[x:y]):return
    return alt,'vowel_recovery'

def merge(pred,readings,index):
    result=deepcopy(pred)
    audit=result['v88']={}
    for k in ('seller_name','seller_address'):
        rows=readings.get(k)
        c=result['fields'][k]
        old=c.get('normalized_value')
        if not rows or not old or c['value_status']!='PRESENT':continue
        audit[k]=dict(previous=old,rows=rows,changed=False)
        fix=choose(old,k,rows,index)
        if not fix and k=='seller_address':
            from .address_consensus import resolve,recover_clipped
            fix=recover_clipped(old,rows,index[k]) or resolve(old,clean_read(k,rows),min(r.get('score') or 0 for r in rows),index[k])
        if not fix and k=='seller_address':
            from .address_accents import align_address
            alt=clean_read(k,rows)
            fix=align_address(old,alt,min(r.get('score') or 0 for r in rows),index[k])
            if fix:
                audit[k]['number_conflict']=nums(fix[0])!=nums(alt)
        if not fix:continue
        value,method=fix
        audit[k].update(changed=True,method=method)
        c.update(normalized_value=value,display_value=value,machine_needs_review=True,
                 review_reasons=list(c.get('review_reasons') or [])+['VERIFY_OCR_CONSENSUS'],
                 extraction_method='secondary_ocr_'+method)
    return result


def repair_roles(doc,pred):
    from .header_v87_trial import bounds
    fields=pred['fields']
    blocks={b['block_id']:b for b in doc['blocks'].values() if b['page']==0}
    changes={}
    def replace(field,b,text):
        cell=fields[field]
        changes[field]=cell.get('normalized_value')
        cell.update(value_status='PRESENT',normalized_value=text,display_value=text,
                    raw_text=b['text'],source_block_ids=[b['block_id']],
                    machine_needs_review=True,review_reasons=['VERIFY_HEADER_ROW'],
                    extraction_method='header_row_recovery')
    def single(field):
        ids=fields[field].get('source_block_ids') or []
        return blocks.get(ids[0]) if len(ids)==1 else None
    seller=single('seller_name')
    if seller and fields['seller_name']['value_status']=='PRESENT':
        x,_,y,h=bounds(seller)
        labels=[b for b in blocks.values() if key(b['text']) in
                ('nhanvien','nhanvin','thungan','nvbh','phucvuboi','cashier','nhanvienbanhang')
                and bounds(b)[1]<=x and abs(bounds(b)[2]-y)<.55*h]
        if len(labels)==1:
            label=labels[0]
            staff=fields['cashier_name']
            if (not staff.get('normalized_value') or single('cashier_name') in (label,seller)) and re.fullmatch(r"[^\d:]{2,55}",seller['text']):
                replace('cashier_name',seller,seller['text'])
            first=min(blocks.values(),key=lambda b:bounds(b)[2])
            if bounds(first)[2]<y-h and re.match(r'^(sieu thi|cua hang|nha sach|nha hang|cong ty|khach san|quan ca phe)\s+\w',norm(first['text']).strip()) and not re.search(r'[:@]|\d{7}',first['text']):
                replace('seller_name',first,first['text'])
            else:
                replace('seller_name',seller,None)
                fields['seller_name'].update(value_status='UNKNOWN',source_block_ids=[],raw_text=None)
    addr=single('seller_address')
    old=fields['seller_address'].get('normalized_value')
    if addr and old and fields['seller_address']['value_status']=='PRESENT':
        line=addr['text'].strip()
        if (len(key(old))>=6 and key(old) in key(line) and len(key(line))>len(key(old))
            and re.match(r'^[a-z]{0,3}\d',norm(line)) and re.search(r'\b(ngo|duong|pho|hem|phuong|quan|xa|ap|thon)\b',norm(line))
            and not re.search(r'[:@]|\d{7}|\b(dt|sdt|tel|fax|mst|hotline|phone|email|ngay|so hd|nhan vien)\b',norm(line))):
            replace('seller_address',addr,line)
    return changes

def predict(page,doc,pred,index):
    from .header_v88_ocr import readers
    from PIL import ImageOps
    if doc.get('scope')!='PP_ASSIGNED_HEADER_ONLY':raise ValueError('Header only')
    adjusted=deepcopy(pred)
    changes=repair_roles(doc,adjusted)
    reads=reread_fields(page,doc,adjusted)
    result=merge(adjusted,reads,index)
    for field,previous in changes.items():
        rows=reads.get(field,[])
        c=result['fields'][field]
        audit=result['v88'].setdefault(field,dict(rows=rows))
        audit.update(previous=previous,changed=True,method='header_row_recovery')
        if not rows or audit.get('previous')==c['normalized_value']:continue
        r=rows[0]
        if field=='seller_name' and (r.get('score') or 0)>=.92 and key(r['pp'])==key(r['text']):
            c.update(normalized_value=r['text'],display_value=r['text'])
        if field=='seller_address' and c['normalized_value']==r['pp']:
            _,base,crop=readers()
            block=next(b for b in doc['blocks'].values() if b['block_id']==r['id'])
            roi=crop(page,block['polygon'])
            dy=max(1,round(roi.height*.1))
            words=r['pp'].split()
            for view in [roi.crop((0,dy,roi.width,roi.height-dy)),ImageOps.expand(roi,(dy,max(1,dy//2)),fill='white')]:
                v=base.recognize_crop(view)
                parts=v['text'].split()
                if v['model_probability']<.85 or len(parts)!=len(words) or nums(v['text'])!=nums(r['pp']):continue
                for i,(a,b) in enumerate(zip(words,parts)):
                    if norm(a)=='tng' and norm(b)=='tang' and i and words[i-1].isdigit() and b.lower()=='tầng':
                        words[i]=b
                    elif a.isalpha() and norm(a)==norm(b) and re.search('[āēīōū]',a,re.I) and b.lower()!=norm(b) and b in r['text'].split():
                        words[i]=b
                    elif a.isalpha() and norm(a)==norm(b) and a.lower()==norm(a) and b.lower()!=norm(b):
                        words[i]=b
            text=' '.join(words)
            text=re.sub(r'\b[Nn]g[öôốõòóo](?=\s+\d+\b)','Ngõ',text)
            c.update(normalized_value=text,display_value=text)
    from .header_row_recovery import recover
    recover(page,doc,result,index)
    return result
