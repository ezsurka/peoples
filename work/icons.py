"""Make browser and launcher icons from the inline compass in the atlas header."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import struct

HERE=Path(__file__).resolve().parent
DIR=HERE/'icons'
PNG={32:'favicon-32.png',180:'apple-touch-icon.png',192:'icon-192.png',512:'icon-512.png'}
SIZES=(16,32,48,64,256)


def compass():
    header=(HERE/'site/template.html').read_text().split('<div class="brand">',1)[1]
    drawing=header.split('<svg',1)[1].split('>',1)[1].split('</svg>',1)[0].strip()
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 46 46" fill="none" stroke="#164f50" stroke-width="1.55">
  <title>Peoples of Europe</title>
  <circle cx="21" cy="21" r="22.6" fill="#fffaf0" stroke="#d7ddcd" stroke-width=".55"/>
  {drawing}
</svg>
'''


def version(svg):
    return hashlib.sha256(svg.encode()).hexdigest()[:12]


def browser_tags():
    svg=compass()
    v=version(svg)
    if (DIR/'version.txt').read_text().strip()!=v:
        raise ValueError('The header compass changed. Run python3 icons.py to refresh the raster versions.')
    return f'''<link rel="icon" href="/favicon.ico?v={v}" sizes="16x16 32x32 48x48 64x64 256x256">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png?v={v}">
<link rel="icon" type="image/svg+xml" sizes="any" href="/favicon.svg?v={v}">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png?v={v}">
<link rel="manifest" href="/site.webmanifest">'''


def offline_tag():
    data=base64.b64encode(compass().encode()).decode()
    return f'<link rel="icon" type="image/svg+xml" sizes="any" href="data:image/svg+xml;base64,{data}">'


def publish(dest):
    svg=compass()
    (dest/'favicon.svg').write_text(svg)
    for name in ['favicon.ico',*PNG.values()]:
        shutil.copyfile(DIR/name,dest/name)
    info={'name':'Peoples of Europe','short_name':'Peoples','start_url':'/',
          'display':'browser','background_color':'#fffaf0','theme_color':'#fcfaf5',
          'icons':[{'src':f'/{PNG[n]}?v={version(svg)}','sizes':f'{n}x{n}','type':'image/png'}
                   for n in (192,512)]}
    (dest/'site.webmanifest').write_text(json.dumps(info,indent=2)+'\n')


def render():
    from playwright.sync_api import sync_playwright
    svg=compass()
    DIR.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page()
        page.context.set_offline(True)
        data=page.evaluate("""async ([svg,sizes])=>{
          const img=new Image();
          img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
          await img.decode();
          return sizes.map(n=>{
            const canvas=document.createElement('canvas');
            canvas.width=canvas.height=n;
            canvas.getContext('2d').drawImage(img,0,0,n,n);
            return [n,canvas.toDataURL('image/png').split(',')[1]]
          })
        }""",[svg,sorted(set(SIZES)|PNG.keys())])
        browser.close()
    files={size:base64.b64decode(contents) for size,contents in data}
    for size,name in PNG.items():
        (DIR/name).write_bytes(files[size])
    # ICO directory entries refer to embedded PNGs. Zero denotes a side of 256.
    buf=struct.pack('<HHH',0,1,len(SIZES))
    offset=6+16*len(SIZES)
    for size in SIZES:
        length=len(files[size])
        buf+=struct.pack('<BBBBHHII',size%256,size%256,0,0,1,32,length,offset)
        offset+=length
    (DIR/'favicon.ico').write_bytes(buf+b''.join(files[n] for n in SIZES))
    (DIR/'version.txt').write_text(version(svg)+'\n')


if __name__=='__main__':
    render()
