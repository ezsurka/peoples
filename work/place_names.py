"""Attach published local and historic names without joining census series.

GeoNames CC BY 4.0, country extracts and language-tagged alternate names.
The census gazetteer's IDs are primary. A missing ID requires a unique
matching name within 3 km. Coordinates by themselves are never evidence.
"""
from collections import defaultdict, Counter
import csv, json, math, sys, unicodedata, re
from pathlib import Path
from zipfile import ZipFile
from collections_atlas import supplements

LANGUAGES={
    'en':'English','sq':'Albanian','be':'Belarusian','bs':'Bosnian','bg':'Bulgarian',
    'hr':'Croatian','cs':'Czech','nl':'Dutch','et':'Estonian','fi':'Finnish','fr':'French',
    'de':'German','el':'Greek','hu':'Hungarian','ga':'Irish','it':'Italian','la':'Latin',
    'lv':'Latvian','lt':'Lithuanian','mk':'Macedonian','pl':'Polish','ro':'Romanian',
    'ru':'Russian','rue':'Rusyn','sr':'Serbian','sk':'Slovak','sl':'Slovenian',
    'es':'Spanish','sv':'Swedish','tr':'Turkish','uk':'Ukrainian','cy':'Welsh','yi':'Yiddish',
    'rom':'Romani','lld':'Ladin','rm':'Romansh','rup':'Aromanian','sco':'Scots','gd':'Scottish Gaelic'
}
LOCAL=dict(x.split(':') for x in (
    'AT:de AL:sq BG:bg BY:be CZ:cs DE:de EE:et ES:es FI:fi GR:el HR:hr HU:hu IT:it LT:lt LV:lv '
    'MD:ro MK:mk PL:pl RO:ro RS:sr SI:sl SK:sk UA:uk').split())

# The gazetteer has one preferred title, but a country can have several
# present-day languages. These sets only control the map's typography.
# https://www.unicode.org/cldr/charts/49/supplemental/territory_language_information.html
MAP_LANGUAGES={co:[lang] for co,lang in LOCAL.items()}
MAP_LANGUAGES.update(BA=['bs','hr','sr'],BY=['be','ru'],CH=['de','fr','it','rm'],
                     EL=MAP_LANGUAGES['GR'],FI=['fi','sv'],GB=['en'],IE=['ga','en'],
                     ME=['sr'],XK=['sq','sr'])
NAME_MATCH_KM=3


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold().replace('ł','l').replace('đ','d')) if c.isalnum())


def clean(s):
    return unicodedata.normalize('NFC',s.strip().translate(str.maketrans('ŞşŢţ','ȘșȚț')))


def rows(path):
    with ZipFile(path) as z:
        with z.open(next(k for k in z.namelist() if k.lower()==path.stem.lower()+'.txt')) as data:
            for row in data:
                yield row.decode('utf8').rstrip('\r\n').split('\t')


def names(folder):
    db={k:json.loads(Path('built',k+'.json').read_text()) for k in
        ('census','official','regional','new_tables','ext','extraLabels','spatial')}
    supplements(db)
    places=db['census']
    needed={str(p[7]) for p in places if str(p[7]).isdigit()}
    missing=defaultdict(list)
    for p in places:
        if str(p[7]) in needed or p[6].startswith('TOTU'):continue
        for word in set([p[0],*p[1].split(' · ')]):
            if word:missing[norm(word)].append(p)
    gaz={}
    near=defaultdict(set)
    for path in sorted(folder.glob('??.zip')):
        co=path.stem
        for row in rows(Path('ro.zip' if co=='RO' else path.name)):
            uid,name,ascii_name,other,y,x,kind,feature=row[:8]
            if uid not in needed and kind!='P':continue
            if uid not in needed and norm(name) not in missing and norm(ascii_name) not in missing:continue
            x,y=float(x),float(y)
            if kind=='P':
                for p in missing.get(norm(name),[]):
                    distance=math.hypot((x-p[3])*math.cos(math.radians(y)),y-p[4])*111.2
                    if distance<=NAME_MATCH_KM:near[p[6]].add(uid)
            gaz[uid]=(co,clean(name),x,y)
    aliases=defaultdict(list)
    for path in sorted(folder.glob('??.zip')):
        for row in rows(path):
            if len(row)<8:continue
            aid,uid,lang,word,preferred,short,spoken,old=row[:8]
            if uid not in gaz:continue
            if lang not in LANGUAGES and not (old and re.fullmatch('[a-z]{2,3}|',lang)):continue
            word=clean(word)
            if not word or len(word)>115 or not any(c.isalpha() for c in word):continue
            # Distinguish variants explicitly marked as historical from
            # present-day exonyms. Do not rank foreign transliterations as
            # traditional local names merely because they appear in a dump.
            aliases[uid].append((lang,word,preferred=='1',old=='1',short=='1' or spoken=='1'))
    varga={}
    with open('Transylvania-1910-1920.csv',encoding='utf-8-sig') as file:
        for record in csv.DictReader(file):
            if record['GISta_1910_ID'] and record['historical_name']:
                varga[record['GISta_1910_ID']]=clean(record['historical_name'])
    out={}
    stats=Counter()
    for p in places:
        title,second,_,x,y,history,k,uid=p[:8]
        uid=str(uid)
        if uid not in gaz and len(near[k])==1:
            uid=next(iter(near[k]))
            stats['additional']+=1
        co,place,xx,yy=gaz.get(uid,('','',x,y))
        if not co:uid=''
        # Some links locate a historic district or a predecessor. Do not
        # borrow aliases of a separate town just because it is the seat.
        forms=aliases.get(uid,())
        if uid and (math.hypot((xx-x)*math.cos(math.radians(y)),yy-y)*111.2>10 or
                    not {norm(v) for v in [title,*second.split(' · ')] if v}.intersection({norm(place),*(norm(a[1]) for a in forms)})):
            co=uid=place=''
            forms=[]
        local=LOCAL.get(co,'')
        current=clean(title)
        same=lambda a,b:norm(a)==norm(b)
        by_lang=defaultdict(list)
        for lang,text,pref,old,short in forms:
            by_lang[lang].append((int(old),int(short),int(not pref),text))
        if not local:
            local=next((l for l,w,pref,old,short in forms if pref and not old and same(w,current)),'')
        # Preserve local Latin-script spellings used in the atlas. Use a
        # verified endonym for translated city names, such as Wien / Vienna.
        if local and by_lang.get(local):
            options=sorted(by_lang[local])
            chosen=next((w for old,short,low,w in options if not old and not short and not low),None)
            if chosen and (same(chosen,current) or same(chosen,place) or same(chosen,second)) and not same(chosen,current):
                current=chosen
        lang_of={norm(w):l for l,w,pr,old,sh in forms if l and not sh}
        primary={}
        other=set()
        def add(lang,word,main=False,historic=False):
            word=clean(word)
            if not word or same(word,current):return
            if main and lang and lang!=local and lang not in primary:
                primary[lang]=word
            else:
                other.add((lang,word,int(historic)))
        if k in varga:add('hu',varga[k],True,True)
        for old in second.split(' · '):
            if not old:continue
            hungarian=(k in varga or (k.startswith('RO') and any(r[2].startswith('v') for r in history))
                       or (co not in ('HU','HR') and re.fullmatch('M[0-9]+',k)))
            lang='hu' if hungarian else lang_of.get(norm(old),'')
            add(lang,old,True,True)
        if title!=current:add('en' if any(l=='en' and same(w,title) for l,w,*_ in forms) else lang_of.get(norm(title),''),title)
        for lang,values in by_lang.items():
            for old,short,low,word in sorted(values):
                if old:
                    add(lang,word,False,True)
                elif lang in LANGUAGES and not short:
                    add(lang,word,not low or lang in ('de','hu','ro') or lang==local)
        # Keep older names from the original gazetteer/census identifiers.
        for r in history:
            if len(r)<=6 or not isinstance(r[6],str):continue
            if r[2] in ('h00','h20','h30','h41','hr00') and not r[6].startswith('Combined'):
                text=r[6].split(' · ')[0]
                if not any(x in text for x in (' + ','/','•',';')) and len(text)<=62:
                    add('hr' if r[2]=='hr00' else 'hu',text,False,True)
        seen={norm(v) for v in primary.values()}
        rest=sorted((l,w,b) for l,w,b in other if norm(w) not in seen)
        if not (rest or primary or current!=title):continue
        out[k]=[local,current if current!=title else '',primary,rest,uid]
        stats['places']+=1
        stats['tagged']+=bool(primary)
        stats['historical variants']+=sum(b for l,w,b in rest)
    print(stats)
    return dict(languages=LANGUAGES,places=out)


if __name__=='__main__':
    data=names(Path(sys.argv[1] if len(sys.argv)>1 else 'alternate-names'))
    for k in ['M3700001','M5700001','M3712009','A101023','M4611017','M1900001']:
        print(k,str(data['places'].get(k))[:320])
    Path('built/placeNames.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
