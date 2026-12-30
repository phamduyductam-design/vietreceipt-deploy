import copy,re,unicodedata
from collections import Counter
from difflib import SequenceMatcher
def norm(x):
    return ''.join(c for c in unicodedata.normalize('NFD',x.lower().replace('đ','d')) if not unicodedata.combining(c))
def key(x):return re.sub('[^a-z0-9]','',norm(x))
def nums(x):return re.findall(r'\d+',x)
def clean(x):return ' '.join(unicodedata.normalize('NFC',x).split()).strip(' ,;')
def candidates(raw,field,index):
    a=key(raw);isaddr=field=='seller_address'
    for b,(s,n,v) in index[field].items():
        if abs(len(a)-len(b))>max(len(b)*.28,2) or nums(raw)!=nums(s):continue
        ratio=SequenceMatcher(None,a,b,autojunk=False).ratio()
        if ratio>=.6:yield ratio,b,s,n,v



def restore(raw,field,index,views=()):
    cand=sorted(candidates(raw,field,index),reverse=True)
    if not cand:return
    ratio,b,s,n,v=cand[0]
    if len(cand)>1 and ratio-cand[1][0]<.055:return
    a=key(raw)
    if s.casefold()==raw.casefold():return
    votes=0
    if a==b:
        # Transfer only accents to corresponding letters. Preserve punctuation.
        if len(raw)!=len(norm(raw)) or len(s)!=len(norm(s)):return
        chars=iter(c for c in s if c.isalnum())
        t=[]
        for c in raw:
            if not c.isalnum():t.append(c);continue
            x=next(chars,'')
            if norm(x)!=norm(c):return
            t.append((x.upper() if c.isupper() else x.lower()) if c.isascii() else c)
        s=''.join(t)
        if field=='seller_address':
            end=s.split()[-2:]
            if len(end)==2 and all(x.isalpha() for x in end):
                tail=' '.join(end)
                choices=Counter()
                for text,count,_ in index[field].values():
                    phrase=' '.join(text.split()[-2:])
                    if norm(phrase)==norm(tail):choices[phrase]+=count
                if choices:
                    phrase,nvotes=choices.most_common(1)[0]
                    if nvotes>=10 and nvotes>=sum(choices.values())*.9 and phrase!=tail:
                        votes=sum(phrase.lower() in x.lower() for g in views for x,conf in g if conf>=.85)
                        if votes>=3:s=s[:-len(tail)]+phrase
    elif field=='seller_address':
        if len(a)<22 or ratio<.93 or n<4 or v<3:return
        # Never remove an already recovered accent or transfer a different house number.
        if nums(raw)!=nums(s):return
        for tag,i,j,k,l in SequenceMatcher(None,norm(raw),norm(s),autojunk=False).get_opcodes():
            if tag=='equal':
                for off,c in enumerate(raw[i:j]):
                    if not c.isascii() and s[k+off].isascii():s=s[:k+off]+c+s[k+off+1:]
    else:
        if n<5 or len(a)<7 or ratio<.7 or not views:return
        votes=sum(1 for g in views for x,conf in g if conf>.45 and nums(x)==nums(raw) and SequenceMatcher(None,key(x),b).ratio()>=.81)
        if votes<3:return
    if s==raw:return
    return dict(value=s,similarity=round(ratio,4),source_count=n,spelling_count=v,crop_votes=votes)

def apply(old,index,cache):
    new=copy.deepcopy(old);audit=new['v86']={}
    for k in ('seller_name','seller_address'):
        c=new['fields'].get(k,{});raw=c.get('normalized_value')
        if not raw or c.get('value_status')!='PRESENT':continue
        views=[g for i in c.get('source_block_ids',[]) for g in cache.get(i,[])]
        fix=restore(raw,k,index,views)
        if not fix:continue
        audit[k]=dict(previous=copy.deepcopy(c),**fix)
        c.update(normalized_value=fix['value'],display_value=fix['value'],machine_needs_review=True,
            review_reasons=list(c.get('review_reasons') or [])+['VERIFY_TRAIN_QA_MATCH'],extraction_method='train_qa_and_ocr')
    return new
