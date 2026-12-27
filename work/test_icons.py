"""Verify the favicon embeds the header compass and works on light and dark tabs."""
from pathlib import Path
import base64, json, struct, sys, tempfile
import xml.etree.ElementTree as ET
from playwright.sync_api import sync_playwright
import icons

with tempfile.TemporaryDirectory() as td:
    dest=Path(td)
    icons.publish(dest)
    svg=(dest/'favicon.svg').read_text()
    assert svg==icons.compass()
    root=ET.fromstring(svg)
    assert root[1].get('fill')=='#fffaf0' and float(root[1].get('r'))>21
    data=(dest/'favicon.ico').read_bytes()
    assert struct.unpack_from('<HHH',data)==(0,1,len(icons.SIZES))
    for j,n in enumerate(icons.SIZES):
        w,h,_,_,_,_,length,start=struct.unpack_from('<BBBBHHII',data,6+16*j)
        png=data[start:start+length]
        assert w==h==n%256 and png.startswith(b'\x89PNG')
        assert struct.unpack_from('>II',png,16)==(n,n)
    for n,name in icons.PNG.items():
        assert struct.unpack_from('>II',(dest/name).read_bytes(),16)==(n,n)
    assert len(json.loads((dest/'site.webmanifest').read_text())['icons'])==2
    assert icons.version(svg) in icons.browser_tags()
    src=icons.offline_tag().split('href="')[1].split('"')[0]
    assert base64.b64decode(src.split(',')[1]).decode()==svg
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        p=browser.new_page(viewport={'width':530,'height':132},device_scale_factor=2)
        p.context.set_offline(True)
        sizes=[16,24,32,72]
        row=''.join(f'<img width="{s}" height="{s}" src="{src}" alt="">' for s in sizes)
        p.set_content('<style>body{display:flex;margin:0}div{width:50%;height:132px;display:flex;align-items:center;justify-content:space-evenly}</style>'+
                      '<div style="background:#fafafa">'+row+'</div><div style="background:#232629">'+row+'</div>')
        assert p.evaluate("""async()=>{
            for(const image of document.images){
                await image.decode();
                const c=document.createElement('canvas').getContext('2d'),n=image.width;
                c.drawImage(image,0,0,n,n);
                const pix=c.getImageData(0,0,n,n).data;
                if(pix[3]!==0)return false;
                let dark=0,light=0,rust=0;
                for(let i=0;i<pix.length;i+=4){
                    if(pix[i+3]<220)continue;
                    if(pix[i+1]<150&&pix[i]<100)dark++;
                    if(pix[i+1]>214)light++;
                    if(pix[i]>pix[i+1]+35)rust++;
                }
                if(!rust||light<.24*n*n||dark<.02*n*n)return false
            }
            return true
        }""")
        if len(sys.argv)>1:p.screenshot(path=sys.argv[1])
        browser.close()
    print('Compass, SVG, ICO, launcher icons and tab-size contrast OK')
