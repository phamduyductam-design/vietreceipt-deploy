"""Transfer accents between aligned address words without replacing house numbers."""
import re
from .header_v86 import key, norm, nums

ADMIN = set('số đường phường quận huyện tỉnh xã phố ngõ hẻm ấp thôn tổ tầng thị thành'.split())
WORD = re.compile(r'\w+')

def align_address(raw, alt, score, lex=None):
    if not alt or score < .87 or len(key(raw)) < 10:
        return
    if any(re.search(r'@|https?://|\b(?:tel|fax|dt|sdt|mst|hotline|email|ngay|nhan vien)\b|\d{8}', norm(t)) for t in (raw,alt)):
        return
    a,b = WORD.findall(raw), WORD.findall(alt)
    if len(a)!=len(b) or len(a)<4:
        return
    anchors=[key(x)==key(y) for x,y in zip(a,b)]
    if sum(anchors)<.60*len(a):
        return
    out=a.copy()
    # OCR sometimes renders the label Số as S6. Require a second reading,
    # a following house number and a street marker before treating it as a label.
    if (a[0].lower() in ('s6','s') and b[0].lower()=='số' and a[1].isdigit()
            and b[1].isdigit() and any(w.lower() in ('đường','phố','ngõ','hẻm') for w in b[2:5])):
        out[0]=b[0]
    for i,(x,y) in enumerate(zip(a,b)):
        if key(x)=='dung' and y.lower()=='đường' and i and a[i-1].isdigit():
            out[i]=y
            continue
        if key(x)=='tinh' and key(y)=='tinh' and i+2<len(a):
            if y.lower()!='tỉnh':
                continue
        if not anchors[i] or not x.isalpha() or y.lower()==norm(y):
            continue
        if x.lower()==y.lower() or len(x)<2:
            continue
        admin=y.lower() in ADMIN
        # Personal names and localities need a matching neighboring word.
        supported=any(0<=j<len(a) and anchors[j] and a[j].isalpha() and len(a[j])>=2
                      for j in (i-1,i+1))
        if not admin and (not supported or x.lower()!=norm(x) or score<.90):
            continue
        if x.lower()!=norm(x) and not (admin and (x.lower() in ('só','sô') or any(ch in x.lower() for ch in 'āēīōūöü') or y.lower()=='đường')):
            continue
        out[i]=y.upper() if x.isupper() else y
    parts=iter(out)
    value=WORD.sub(lambda m:next(parts),raw)
    if lex:
        value=grounded_phrases(value,alt,lex)
    if value==raw:return
    if nums(value)!=nums(raw[2:] if a[0].lower()=='s6' and out[0]!=a[0] and raw.lower().startswith('s6') else raw):
        return
    return value,'aligned_address_accents'

def grounded_phrases(value, alt, lex):
    """Use unique TRAIN phrases only when both readings agree on the base letters."""
    a,b=WORD.findall(value),WORD.findall(alt)
    if len(a)!=len(b):
        return value
    out=a.copy()
    for i in range(len(a)-1):
        x,y=a[i:i+2]
        if not x.isalpha() or not y.isalpha() or len(x+y)<6:
            continue
        left,right=b[i:i+2]
        if key(y)!=key(right):
            continue
        if key(x)!=key(left):
            if not any(key(left)[j] in 'aeiouy' and key(left)[:j]+key(left)[j+1:]==key(x) for j in range(len(key(left)))):
                continue
        candidates=set()
        for text,n,v in lex.values():
            if n<4 or v<3:continue
            tokens=WORD.findall(text)
            for u,w in zip(tokens,tokens[1:]):
                if (key(u),key(w))==(key(left),key(right)):
                    candidates.add((u.lower(),w.lower()))
        if len(candidates)!=1:continue
        for j,t in enumerate(candidates.pop(),i):
            if t==norm(t) or not a[j][0].isupper():continue
            out[j]=t.upper() if a[j].isupper() else t.capitalize()
    words=iter(out)
    return WORD.sub(lambda m:next(words),value)
