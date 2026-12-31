"""Recover adjacent Header lines and explicitly labelled receipt metadata."""
import re
from datetime import date
from .header_v86 import key,norm,nums
from .header_v87_trial import bounds
from .address_consensus import ratio

def continuation(row,following,lex):
    if (row.get('score') or 0)<.85:return
    a,b=row['pp'],row['text']
    if len(key(b))<9 or not key(following).isalpha() or len(key(following))<3:return
    if nums(a)!=nums(b) or ':' in following or '@' in following:return
    found=set()
    for text,n,v in lex.values():
        if n<4 or v<3 or nums(text)!=nums(b):continue
        if not key(text).endswith(key(following)):continue
        prefix=key(text)[:-len(key(following))]
        if key(b)==prefix and ratio(a,prefix)>=.8:
            found.add(text)
    if len(found)==1:return found.pop()

def clock(text,day):
    m=re.search(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b',text)
    if not m:return
    d,mo,y=map(int,m.groups())
    try:
        if date(y,mo,d).isoformat()!=day:return
    except ValueError:return
    suffix=text[m.end():].strip(' ()')
    pat=r'\b(0?[1-9]|1[012])[:. ]([0-5]\d)\s*(CH|SA|AM|PM)\b'
    if re.sub(pat,'',suffix,flags=re.I).strip(' ,-()'):return
    times={f"{int(h)%12+(12 if ap.upper() in ('CH','PM') else 0):02d}:{mm}" for h,mm,ap in re.findall(pat,suffix,re.I)}
    if len(times)==1:return times.pop()

def recover(page,doc,result,lex):
    from .header_v88_ocr import readers
    blocks=sorted((b for b in doc['blocks'].values() if b['page']==0),key=lambda b:bounds(b)[2])
    fields=result['fields']
    def update(k,value,src,method):
        cell=fields[k]
        audit=result['v88'].setdefault(k,dict(previous=cell.get('normalized_value'),rows=[]))
        audit.update(changed=True,method=method,evidence=[b['text'] for b in src])
        cell.update(value_status='PRESENT',normalized_value=value,display_value=value,
                    raw_text=' '.join(b['text'] for b in src),source_block_ids=[b['block_id'] for b in src],
                    machine_needs_review=True,review_reasons=['VERIFY_HEADER_ROW'],extraction_method=method)
    for k in ('seller_name','seller_address'):
        rows=result['v88'].get(k,{}).get('rows',[])
        if len(rows)!=1:continue
        for first,second in zip(blocks,blocks[1:]):
            if first['block_id']!=rows[0]['id']:continue
            l,r,y,h=bounds(first)
            x,z,t,g=bounds(second)
            if not (.45*h<t-y<1.7*h and .55*h<=g<=1.45*h and l<=(x+z)/2<=r):continue
            val=continuation(rows[0],second['text'],lex[k])
            if val:update(k,val,[first,second],'train_verified_continuation')
    def reread(b):
        _,base,crop=readers()
        v=base.recognize_crop(crop(page,b['polygon']))
        return v['text'] if v['model_probability']>=.86 and not v['decode_hit_length_limit'] else ''
    extra=address_neighbor(blocks,fields,lex['seller_address'],reread)
    if extra:update('seller_address',*extra)
    if fields['invoice_number']['value_status'] in ('UNKNOWN','UNREADABLE'):
        options=[]
        for title,b in zip(blocks,blocks[1:]):
            if not re.match(r'^hoa(?:don|dn)|^bienlai',key(title['text'])):continue
            m=re.fullmatch(r'\s*s(?:o)?\s*[:：]\s*(\d{4,16})\s*',norm(b['text']))
            if m and re.fullmatch(r'\s*so\s*[:：]\s*'+m[1]+r'\s*',norm(reread(b))):
                options.append((m[1],b))
        if len(options)==1:update('invoice_number',options[0][0],[options[0][1]],'confirmed_receipt_number')
    dt=fields['invoice_date']
    day=dt.get('date_value') or dt.get('normalized_value')
    if dt['value_status']=='PRESENT' and day and not dt.get('time_value') and len(day)==10:
        options=[(clock(b['text'],day),b) for b in blocks if key(b['text']).startswith('ngay')]
        if len(options)==1:
            tm,b=options[0]
            if tm and clock(reread(b),day)==tm:
                update('invoice_date',day+'T'+tm,[b],'confirmed_meridiem')
                dt.update(time_value=tm,date_value=day)

def address_neighbor(blocks,fields,lex,reread):
    """Look only immediately below a merchant or above an administrative suffix."""
    cell=fields['seller_address']
    old=cell.get('normalized_value') or ''
    missing=not old and cell.get('value_status') in ('UNKNOWN','UNREADABLE','ABSENT')
    if not missing and not (old and re.match(r'^(?:p\.|q\.|tp\.|phuong\b|quan\b|xa\b|huyen\b|tinh\b|thanh pho\b)',norm(old))):
        return
    anchor=fields['seller_name'] if missing else cell
    ids=anchor.get('source_block_ids') or []
    if len(ids)!=1 or anchor.get('value_status')!='PRESENT':return
    first=next((b for b in blocks if b['block_id']==ids[0]),None)
    if not first:return
    l,r,y,h=bounds(first)
    options=[]
    for b in blocks:
        x,z,t,g=bounds(b)
        gap=(t-y if missing else y-t)
        if not (.45*h<gap<1.85*h and .5*h<=g<=1.55*h and min(r,z)-max(l,x)>.55*min(r-l,z-x)):continue
        options.append(b)
    if len(options)!=1:return
    b=options[0]
    if b['block_id'] in (fields['seller_name'].get('source_block_ids') or []):return
    raw=b['text']
    reject=r'[@:：]|\d{7}|\b(tel|hotline|fax|dt|sdt|mst|email|www|nhan vien|thu ngan|ngay|hoa don|phieu|bien lai|khach hang|ma so|dien thoai)\b'
    if len(key(raw)) < (8 if missing else 6) or re.search(reject,norm(raw)):return
    if not missing and (not nums(raw) or not re.search(r'\b(khu|to|duong|pho|hem|ngo|thon|ap|so|tang|kp)\b',norm(raw))):return
    alt=reread(b)
    if not alt or re.search(reject,norm(alt)) or nums(raw)!=nums(alt) or ratio(raw,alt)<.72:return
    if missing:
        known=lex.get(key(alt))
        if not (known and known[1]>=4 and known[2]>=3 and key(known[0])==key(alt)):
            if ratio(raw,alt)<.88 or not re.search(r'\b(dia chi|duong|phuong|huyen|quan|thon|ngo|hem)\b',norm(alt)):return
        return alt,[b],'address_below_seller'
    if not re.search(r'\b(khu|to|duong|pho|hem|ngo|thon|ap|so|tang|kp)\b',norm(alt)) or key(alt) in key(old):return
    alt=re.sub(r'\bT[ôốồớó](?=\s+\d+\s+(?:khu|phuong|ap|thon|kp)\b)','Tổ',alt,flags=re.I)
    return alt.rstrip(' ,')+', '+old,[b,first],'address_above_district'
