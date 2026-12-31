"""Header-only experiment. Keep full branch names and expose brand separately."""
from .header_v86 import key, norm, copy, re, SequenceMatcher

def bounds(b):
    xs,ys=([p[c] for p in b['polygon']] for c in 'xy')
    return min(xs),max(xs),(min(ys)+max(ys))/2,max(ys)-min(ys)

def merchant(blocks, labels, lex):
    anchors=[b for b in blocks if b['block_id'] in labels and key(b['text']) in ('merchant','tendonvi','merchantname')]
    if len(anchors)!=1:return
    a=anchors[0]
    x,right,y,h=bounds(a)
    candidates=[]
    for b in blocks:
        if b['page']!=a['page']:continue
        left,_,cy,ch=bounds(b)
        if left>right and 0<ch and abs(cy-y)<=max(h*1.6,ch*1.75):
            candidates.append((left,cy,ch,b))
    for _,cy,ch,_ in candidates:
        row=sorted([t for t in candidates if abs(t[1]-cy)<=.55*min(ch,t[2])],key=lambda t:t[0])
        raw=' '.join(t[3]['text'] for t in row)
        k=key(raw)
        if len(k)<5 or re.search(r'\d{5}',raw):continue
        matches=[(v[0],j) for j,v in lex.items() if v[1]>=5 and
                 (k==j or (len(k)>=12 and j[1:]==k and j[0].isalpha()))]
        if len(matches)==1:
            name,j=matches[0]
            yield (name if k!=j else raw,raw,tuple(t[3]['block_id'] for t in row))

def apply(old,doc,index):
    if doc.get('scope')!='PP_ASSIGNED_HEADER_ONLY':raise ValueError('Header only')
    new=copy.deepcopy(old)
    audit=new['v87_trial']={}
    c=new['fields']['seller_name']
    if c.get('value_status')!='PRESENT':return new
    v=c['normalized_value']
    lex=index['seller_name']
    if key(v) in ('merchant','tendonvi','merchantname'):
        found=set(merchant(doc['blocks'].values(),c.get('source_block_ids',[]),lex))
        audit['original']=copy.deepcopy(c)
        if len(found)==1:
            v,raw,ids=found.pop()
            c.update(normalized_value=v,display_value=v,raw_text=raw,source_block_ids=list(ids),
                     extraction_method='header_right_row_qa_match')
        else:
            c.update(value_status='AMBIGUOUS',normalized_value=None,display_value=None,
                     raw_text=None,source_block_ids=[],extraction_method='unresolved_merchant')
        c.update(machine_needs_review=True,review_reasons=['VERIFY_MERCHANT_ROW'])
        if len(found) or not c['normalized_value']:return new
    # Require a standalone name and multiple longer variants in TRAIN.
    for k,(brand,n,_) in lex.items():
        if n<10 or len(k)<5 or not key(v).startswith(k):continue
        if not any(key(v[:m.end()])==k for m in re.finditer(r'\w+',v)):continue
        if sum(j.startswith(k) and j!=k and z[1]>=4 for j,z in lex.items())>=2:
            audit.setdefault('brand_suggestions',[]).append(brand)
    return new
