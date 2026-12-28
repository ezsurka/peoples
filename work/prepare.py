"""Import public sources in a fresh working directory. Work on a copy when refreshing the research."""
from pathlib import Path
import subprocess as sp
import sys,csv,hashlib,zipfile,shutil,time
def run(*args,stdout=None):
    print('Running',*args,flush=True)
    sp.run(args,check=True,stdout=stdout)
def download(f,url):
    import requests
    f.parent.mkdir(parents=True,exist_ok=True)
    if '#years=' in url:
        from statfin import fetch
        f.write_bytes(fetch(url))
        return
    part=f.with_suffix(f.suffix+'.part')
    print('Downloading',url,flush=True)
    with requests.get(url,timeout=(30,180),stream=True) as resp:
        resp.raise_for_status()
        with part.open('wb') as out:
            for chunk in resp.iter_content(1024*1024):out.write(chunk)
    part.replace(f)
    time.sleep(.5)
if __name__=='__main__':
    files=list(csv.reader(open('sources.tsv'),delimiter='\t'))
    hashes=dict(csv.reader(open('inputs-sha256.tsv'),delimiter='\t'))
    for key,url in files:
        f=Path(key)
        if not f.is_file() and '--download' in sys.argv:download(f,url)
        if not f.is_file():raise SystemExit('Missing raw input '+key+'. Supply the files or use --download.')
        with f.open('rb') as src:sha=hashlib.file_digest(src,'sha256').hexdigest()
        if sha!=hashes[key]:
            if '--allow-changed' not in sys.argv:raise SystemExit('Check updated source '+key+' and its layout before using --allow-changed.')
            print('Different input',key,flush=True)
    Path('earth').mkdir(exist_ok=True)
    Path('built').mkdir(exist_ok=True)
    for name in ['cs']+['ne'+str(i) for i in range(2,8)]:
        with zipfile.ZipFile(name+'.zip') as zipped:
            for entry in zipped.namelist():
                path=Path(entry)
                if path.suffix not in ('.shp','.shx','.dbf'):continue
                with zipped.open(entry) as src,(Path('earth')/path.name).open('wb') as dest:shutil.copyfileobj(src,dest)
    for f in Path('pdf').glob('*.pdf'):run('pdftotext','-layout',f,f.with_suffix('.txt'))
    run('pdftotext','-layout','-f','302','-l','315','budlong.pdf','budap.txt')
    run('pdftotext','-layout','bud.pdf','bud.txt')
    for table in ('MO_1880_etnika_vallas_NEM ÖSSZEVONT','MO_1910_TER_LAK_ETN_telepulesek','MAI_NEV_ES_ORSZAG','MO_NEP_1900'):
        with open(table+'.csv','wb') as out:run('mdb-export','hu.accdb',table,stdout=out)
    with open('hr.csv','wb') as out:run('mdb-export','gi13','HOR_ETN_VALL_1910_POL_POLITIKAI_KOZSEGEK',stdout=out)
    for script in ['census','add_tk','regions','budapest','expand','augment','swiss','modern','geo','link_places','local_areas','boundary_detail','south_tyrol','spatial','romania_2021','official_areas','hungary_1900','hungary_interwar','compare_areas','hungary_counties','hungary_1941','romania_splits','romania_history','partition','oradea','tile_frontiers','regional_boundaries','regional_columns','regional','new_tables','fixed_areas','heg','terrain','audit']:
        if script=='audit':
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                run(sys.executable,'western.py','western',tmp,'built/west.json')
            run(sys.executable,'collect_refinements.py')
            run(sys.executable,'border_fills.py')
            run(sys.executable,'survey_lines.py')
            run(sys.executable,'place_names.py')
        run(sys.executable,script+'.py')
    run(sys.executable,'build.py','../index.html')
