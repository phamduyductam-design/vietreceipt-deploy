"""Address consensus from two OCR outputs and TRAIN-only address spellings."""
import re
from difflib import SequenceMatcher
from .header_v86 import norm,key,nums

def ratio(a,b):
    return SequenceMatcher(None,key(a),key(b),autojunk=False).ratio()

def clean_prefix(raw,alt):
    # A digit in a damaged label is removable only with independent OCR evidence.
    for letter,word in [('s','so'),('t','to')]:
        if re.match(r'^'+word+r'\s+\d',norm(alt)):
            raw=re.sub('^'+letter+r'6(?=\s+\d)',word,raw,flags=re.I)
    return raw

def resolve(raw,alt,score,lex):
    if score<.84 or not raw or not alt:return
    if any(re.search(r'@|https?://|\b(?:tel|fax|hotline|mst|sdt|email|dt|ngay|nhan vien)\b|\d{8}',norm(t)) for t in (raw,alt)):return
    a=clean_prefix(raw,alt)
    if len(key(a))<10 or nums(a)!=nums(alt) or ratio(a,alt)<.74:return
    if key(raw) in lex and raw.casefold()==lex[key(raw)][0].casefold():return
    matches=[]
    for text,n,v in lex.values():
        if n<3 or v<2 or nums(text)!=nums(a) or len(key(text))<12:continue
        u,w=ratio(a,text),ratio(alt,text)
        matches.append(((u+w)/2,min(u,w),text))
    matches.sort(reverse=True)
    if matches:
        mean,low,target=matches[0]
        if mean>=.88 and low>=.79 and (len(matches)==1 or mean-matches[1][0]>=.07):
            # Preserve branch codes and require OCR support for each word.
            tokens=lambda s:re.findall(r'\w+',s)
            pairs=list(zip(tokens(a),tokens(alt)))
            words=tokens(target)
            if len(words)==len(tokens(a))==len(tokens(alt)) and all(
                max(ratio(x,t),ratio(y,t))>=(1 if len(key(t))<=2 or any(c.isdigit() for c in t) else .65)
                for (x,y),t in zip(pairs,words)):
                if target.casefold()!=raw.casefold():
                    # Never strip accents just because the TRAIN label was unaccented.
                    aligned=iter(zip(tokens(raw),words))
                    def keep(m):
                        src,dst=next(aligned)
                        if key(src)==key(dst) and (src.lower()!=norm(src) and dst.lower()==norm(dst)):return src
                        return dst
                    value=re.sub(r'\w+',keep,raw)
                    if nums(value)!=nums(a):return
                    if value.casefold()!=raw.casefold():return value,'address_train_alignment'
                return
    if score<.9 or ratio(a,alt)<.85 or len(raw.split())!=len(alt.split()):return
    out=raw.split()
    for i,(x,y) in enumerate(zip(a.split(),alt.split())):
        k,l=key(x),key(y)
        if not k or not l or not k.isalpha() or not l.isalpha():continue
        # Administrative words and dropped vowels in a near-identical line.
        if y.lower().strip('.,:') in ('số','phố','xã','huyện','phường','quận','đường','tỉnh','thôn','ấp','khu','tổ','ngõ','hẻm') and ratio(x,y)>=.75:
            out[i]=y
        elif len(l)>len(k) and len(k)>=2 and y.lower()!=norm(y) and all(op=='equal' or
              (op=='insert' and re.fullmatch('[aeiouy]{1,2}',l[p:q])) for op,_,_,p,q in SequenceMatcher(None,k,l).get_opcodes()):
            out[i]=y
    # Restore accents only with a matching two-word context in TRAIN.
    for i in range(len(out)-1):
        pair=out[i:i+2]
        if not all(w.strip('.,').isalpha() for w in pair):continue
        keys=list(map(key,pair))
        if sum(map(len,keys))<5:continue
        votes=set()
        for text,n,v in lex.values():
            if n<4 or v<3:continue
            words=re.findall(r'\w+',text)
            for x,y in zip(words,words[1:]):
                if [key(x),key(y)]==keys:votes.add((x,y))
        if len(votes)==1:
            for j,t in enumerate(votes.pop(),i):
                if len(re.findall(r'\w+',out[j]))==1 and t.lower()!=norm(t) and key(alt.split()[j])==key(t):
                    out[j]=re.sub(r'\w+',lambda m:t.lower() if m[0].islower() else t,out[j],count=1)
    # Match longer locality phrases even if one view omits an admin label.
    labels={'xa','phuong','quan','huyen','tinh','tp'}
    positions=[i for i,w in enumerate(out) if key(w) not in labels]
    for i in range(len(positions)-2):
        ids=positions[i:i+3]
        keys=[key(out[j]) for j in ids]
        if min(map(len,keys))<2 or not all(k.isalpha() for k in keys):continue
        if any(key(alt.split()[j])!=key(out[j]) for j in ids):continue
        votes=set()
        for text,n,v in lex.values():
            if n<5 or v<3:continue
            words=[w for w in re.findall(r'\w+',text) if key(w) not in labels]
            for triple in zip(words,words[1:],words[2:]):
                if list(map(key,triple))==keys:votes.add(triple)
        if len(votes)==1:
            for j,t in zip(ids,votes.pop()):
                if t.lower()!=norm(t) and len(re.findall(r'\w+',out[j]))==1:
                    out[j]=re.sub(r'\w+',lambda m:t.lower() if m[0].islower() else t,out[j])
    text=' '.join(out)
    if text!=raw:
        text=re.sub(r'(?<=\w) +(?=(?:huyện|quận|tỉnh|thành phố)\b)',', ',text,flags=re.I)
    if text.casefold()!=raw.casefold() and nums(text)==nums(a):return text,'address_word_alignment'

def recover_clipped(raw,rows,lex):
    """Recover a clipped KIE span only when both readers support the full address."""
    if not rows or len(rows)>4 or len(key(raw))<5:return
    pp=' '.join(r['pp'].strip() for r in rows)
    alt=' '.join(r['text'].strip() for r in rows)
    if min(r.get('score') or 0 for r in rows)<.86:return
    if len(key(pp))<=len(key(raw)) or key(raw) not in key(pp):return
    if nums(pp)!=nums(alt) or nums(raw)!=nums(pp):return
    if any(re.search(r'@|[:：]|\b(?:tel|fax|dt|sdt|mst|hotline|email|ngay|gio|nhan vien|khach hang|so hd)\b|\d{8}',norm(t)) for t in (pp,alt)):return
    words=lambda s:re.findall(r'\w+',s)
    a,b=words(pp),words(alt)
    if len(a)!=len(b) or len(a)<3:return
    choices=[]
    for text,n,v in lex.values():
        ts=words(text)
        if n<4 or v<3 or len(ts)!=len(a) or nums(text)!=nums(pp):continue
        if min(ratio(pp,text),ratio(alt,text))<.84:continue
        if not all(key(z) in (key(x),key(y)) for x,y,z in zip(a,b,ts)):continue
        choices.append(text)
    if len(choices)==1:return choices[0],'address_full_row_consensus'
