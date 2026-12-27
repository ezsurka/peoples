"""Shared name normalization and language counts for the Austrian volumes."""
from functools import lru_cache
import re, unicodedata

special=str.maketrans({'ł':'l','đ':'dj','ß':'ss','ј':'j','ı':'i','ħ':'h','ø':'o','æ':'ae','œ':'oe'})
@lru_cache(maxsize=400000)
def norm(s):return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s.lower().translate(special)))

def lang(r):
    keys={'german':'de','polish':'pl','ruthenian':'rt','romanian':'ro','other':'ot','magyar':'hu','slovak_czech':'skcz','slovene':'sl','serbocroat':'sc','italian':'itl','czech':'csm'}
    if not r['total'].isdigit() or int(r['total'])<=0:return None
    n=int(r['total'])
    if re.search('flagged|uncertain|illegib|unresolved|mismatch|error|failed',r['note'],re.I):return None
    d={keys[k[5:]]:int(v) for k,v in r.items() if k.startswith('lang_') and v and v.isdigit()}
    if r.get('volume')=='bukowina':
        # The Polish and Magyar counts are footnotes breaking out 'other'.
        d['ot']=d.get('ot',0)-d.get('pl',0)-d.get('hu',0)
        if d['ot']<0:return None
    if not d or sum(d.values())<=0:return None
    if 'foreigners' in r:d['foreign']=int(r['foreigners'] or 0)
    elif n>sum(d.values()):d['unlang']=n-sum(d.values())
    if sum(d.values())!=n:return None
    return n,d
def variants(name):
    name=re.sub(r'^([IVX]+\. )?(GB\. |Stadt mit eigenem Statut: |Gerichtsbezirk )?','',name)
    vals=re.split(r', | / | \[|\]|\s+\(',name)
    keys=[]
    for q in vals:
        if q.endswith(')') or not q:continue
        x=norm(re.sub(r'^St\.\s*','Sankt ',q))
        if x and x not in keys:keys.append(x)
    return keys
