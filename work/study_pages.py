"""Build the small regional editions with the same renderer as the main atlas."""
import base64,gzip,hashlib,json,struct,re
from pathlib import Path
import icons

NAMES={'districts':'Poland-1921-1931','trentino':'Trentino-2001-2021'}
TITLES={'districts':'Poland · Districts, 1921 and 1931','trentino':'Trentino · Language groups, 2001–2021'}


def manifest(root,html,compressed,directory='assets'):
    dest=root/directory
    dest.mkdir(parents=True,exist_ok=True)
    size=768*1024
    files=[]
    for j in range(0,len(compressed),size):
        chunk=compressed[j:j+size]
        name=hashlib.sha256(chunk).hexdigest()[:24]+'.bin'
        (dest/name).write_bytes(chunk)
        files.append(directory+'/'+name)
    print(len(files),'compressed assets,',len(compressed),'bytes')
    return html.replace('"bundle"',f'''"bundle" data-bytes="{len(compressed)}" data-manifest='{json.dumps(files,separators=(',',':'))}' ''')


def publish(root,code,css,html,web):
    root.mkdir(exist_ok=True,parents=True)
    titles={'districts':'Explore interwar Poland by district. Compare nationality in 1921 with mother tongue in 1931 on fixed boundaries.',
            'trentino':'Compare municipal census returns for Ladin, Mòcheno and Cimbrian language groups in Trentino from 2001 to 2021.'}
    source=Path('built')
    common={k:json.loads((source/(k+'.json')).read_text())for k in ('modernInfo','historicLines','cities','admin','hydro')}
    common.update(detail=[],prov=[],detailDistricts=[],swiss={},localAreas={k:{}for k in ('czech','galicia','courts','tyrol','counties')},
                  spatial={'targets':{},'parents':{},'anchors':{},'named':{}},partition={'thin':[],'unions':{},'cores':{},'seats':{}},
                  poplinks={},frontiers={'edits':{}},villageRefs={'owners':{},'returns':{}},communes={},comparisons={},
                  municipal={},municipalGroups={},greekParents={},tableTitles={},regions=[],
                  licenses='\n'.join(f.read_text()for f in sorted(Path('fonts').glob('*.LICENSE'))))
    modern=(source/'modern.bin').read_bytes()
    relief=(source/'relief.webp').read_bytes()
    for ch,values in json.loads((source/'chapters.json').read_text()).items():
        raw={**common,**values,'chapter':ch}
        js=json.dumps(raw,ensure_ascii=False,separators=(',',':')).encode('utf-8')
        payload=struct.pack('<III',len(js),0,len(modern))+js+modern+relief
        compressed=gzip.compress(payload,compresslevel=7,mtime=0)
        packed='' if web else base64.b64encode(compressed).decode()
        page=html.replace('</head>',(icons.browser_tags() if web else icons.offline_tag())+'\n</head>')
        page=page.replace('Peoples of Europe · Historical census atlas',TITLES[ch]+' · Peoples of Europe')
        page=re.sub('(<meta name="description" content=")[^"]+',lambda m:m[1]+titles[ch],page)
        if web:page=manifest(root,page,compressed,'assets/editions')
        out=page.replace('/*DATA*/',packed).replace('/*STYLE*/',css).replace('/*CODE*/',code)
        dest=NAMES[ch].lower() if web else NAMES[ch]
        (root/(dest+'.html')).write_text(out)
        (root/(dest+'.csv')).write_bytes(Path(NAMES[ch]+'.csv').read_bytes())
        print(dest,len(out),'characters')
