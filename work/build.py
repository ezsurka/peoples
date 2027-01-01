"""Rebuild the standalone HTML from the atlas sources and compact data."""
import sys,base64,gzip,struct,json,shutil
from pathlib import Path
import updates, icons
from research import map_audit, whole_tables
measuring = len(sys.argv)==3 and sys.argv[2] in ('--audit-input','--scope-input') and sys.argv[1].endswith('.html')
scoped = '--audit-input' not in sys.argv
import map_extent
if not measuring and '--chapters' not in sys.argv:
 map_audit.verify()
from place_names import MAP_LANGUAGES, NAME_MATCH_KM
log=updates.load()
src=Path('site');built=Path('built')
code='\n'.join((src/f).read_text() for f in ('atlas.js','tables.js','i18n.js','polygon-clipping.umd.min.js','regions.js','names.js','modern.js','continuous.js','railways.js','map.js','motion.js','time-motion.js','frontiers.js','fixed.js','refinements.js','linked.js','tiling.js','territory.js','areas.js','comparisons.js','gaps.js','communes.js','coverage.js','panel.js','extras.js','sheet.js','chapters.js','guide.js','data.js','updates.js','assets.js','start.js'))
# Offline maps embed every translation. Hosted maps share immutable language files.
languages=json.loads((built/'placeNames.json').read_text())['languages']
translations={lang:json.loads((src/'locales'/f'{lang}.json').read_text())
              for lang in languages if lang!='en'}
required={'Language','Peoples of Europe','Search places','Data','Sources','Update log','Contact','Export','Subscribe',
          'Map layers','Railways','Partial coverage after 1921.','Legend','Highlight','Groups','Join tiles','No Majority','Include all','Census dates','Through time',
          'Mother tongue','Ethnicity / nationality','Pie charts','Tiles','Historic Tiles','Regional history',
          'How to use the atlas','Show on startup','Map views'}
for lang,values in translations.items():
 if required-values.keys():raise ValueError(f'{lang} is missing {sorted(required-values.keys())}')
 if not all(isinstance(v,str) and v.strip() for v in values.values()):raise ValueError(f'Empty translation in {lang}')
catalogue={'languages':languages,'mapLanguages':MAP_LANGUAGES,'nameMatchKm':NAME_MATCH_KM}
if '--web' in sys.argv:
 import web_assets
 catalogue['files']=web_assets.languages(Path(sys.argv[2]) if len(sys.argv)>2 else Path('../public'), translations)
 catalogue['strings']={}
else:
 catalogue['strings']=translations
code=code.replace('/*LANGUAGES*/null',json.dumps(catalogue,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
html=(src/'template.html').read_text().replace('/*FEED*/',updates.FEED)
code=code.replace('/*RELEASES*/',updates.embedded(log))
code=code.replace('/*ATLAS_RUNTIME*/null',json.dumps(updates.runtime(),separators=(',',':')))
code=code.replace('/*CONTACT_EMAIL*/null',json.dumps(updates.REPLY_EMAIL))
code=code.replace('/*BULGARIA_LICENSE*/',Path('bg-gazetteer-LICENSE.txt').read_text().strip().replace('\n\n','</p><p>'))
fonts=''
for family,style in [('sans-3','normal'),('sans-3','italic'),('serif-4','normal')]:
 for typ in ('latin','latin-ext'):
  file=Path('fonts/package/files')/f'source-{family}-{typ}-wght-{style}.woff2'
  label='Source Sans' if family=='sans-3' else 'Source Serif'
  ranges='U+0100-024F,U+0300-036F,U+1E00-1EFF,U+20A0-20AB,U+2C60-2C7F,U+A720-A7FF' if typ=='latin-ext' else 'U+0000-00FF,U+2000-206F,U+20AC,U+2122,U+2190-21FF,U+2212'
  fonts+='@font-face{font-family:"'+label+'";font-style:'+style+';src:url(data:font/woff2;base64,'+base64.b64encode(file.read_bytes()).decode()+') format("woff2");font-weight:200 900;font-display:swap;unicode-range:'+ranges+'}\n'
css=(src/'atlas.css').read_text().replace('/*FONTS*/',fonts)
import study_pages
if '--chapters' in sys.argv or '--web' in sys.argv:
 study_pages.publish(Path(sys.argv[2]) if len(sys.argv)>2 else Path('../public'),code,css,html,'--web' in sys.argv)
 if '--chapters' in sys.argv:sys.exit(0)
whole_tables.verify()
data={f.stem:json.loads(f.read_text()) for f in sorted(built.glob('*.json')) if f.stem not in ('land','roCodes','chapters','borders','heg')}
# Reuse the normal lazy geometry packets. Undated patches are selected only
# by the continuous survey lookup, never by a census-year lookup.
for unit,patch in data['seamless'].items():
 if isinstance(patch,list):
  variants=data['refinements']['local'].setdefault(unit,[])
  data['seamless'][unit]=len(variants)
  variants.append([[],patch])
import csv
with open('boundary-fit.csv',encoding='utf-8-sig') as file:
 data['refinements']['fits']={
   '|'.join(row[k] for k in ('territory','inventory','vintage','census')):
   [int(row['fine_cells']),int(row['reference_areas']),row['source_series'].split()]
   for row in csv.DictReader(file) if row['use_fine']=='True'}
from collections_atlas import supplements,delta_encode
supplements(data)
from research.integrate import attach
attach(data)
from research.stable import attach_stable
from research.commune_returns import attach_communes
attach_stable(data)
attach_communes(data)
from research.countries import attach_countries
from research.countries.national import data_index
from research.countries.surveys import attach_surveys
from research.countries.rates import attach_rates
country_roster, country_catalogue = attach_countries(data)
# State totals are an independent reporting grid. Keep the 2001 municipal
# comparison areas intact and reconcile the state counts against the country.
from research.austria import attach_states, publish_states
attach_states(data)
from research.czechia import attach_districts
attach_districts(data)
from research.bulgaria import attach_bulgaria
attach_bulgaria(data)
from research.thrace import attach_thrace
attach_thrace(data)
from research.turkey import attach_provinces
attach_provinces(data)
from research.bessarabia import attach_bessarabia
attach_bessarabia(data)
from research.soviet import attach_soviet
attach_soviet(data)
from research.ukraine import attach_ukraine
attach_ukraine(data)
from research.check_rosters import verify_observations
verify_observations(data['census'])
survey_catalogue = attach_surveys(data, country_roster)
rate_catalogue = attach_rates(data, country_roster)
data['regionGroups']=json.loads(Path('regional-groups.json').read_bytes())
data['regionShapes']=json.loads(Path('regional-boundaries.json').read_bytes())
selection=[] if measuring and scoped else None
modern=map_extent.reduce_map(data,selection) if scoped else (built/'modern.bin').read_bytes()
data['dataIndex'] = data_index(country_roster, data)
if scoped:map_extent.regional(data,selection)
if selection is not None:map_extent.write_audit(data, selection, Path(sys.argv[1]).with_suffix('.csv'))
if not measuring:data['dataIndex'].update(map_audit.map_index(scoped))
delta_encode(data['official']['tiles'])
data['licenses']='\n'.join(f.read_text() for f in sorted(Path('fonts').glob('*.LICENSE')))
if '--web' in sys.argv:
 # Only this directory goes to the public host. Fingerprinted parts can be
 # cached across visits and retried individually on slow mobile connections.
 root=Path(sys.argv[2]) if len(sys.argv)>2 else Path('../public')
 (root/'assets').mkdir(parents=True,exist_ok=True)
 shutil.copyfile('research/extent/dataset-audit.csv',root/'dataset-audit.csv')
 from research.publish import publish as publish_datasets
 publish_datasets(root, data['additions'])
 from research.countries.publish import publish as publish_countries
 publish_states(data, root)
 for name in map_audit.REPORTS:shutil.copyfile(map_audit.PUBLIC/name,root/name)
 publish_countries(root, country_roster, country_catalogue, survey_catalogue, rate_catalogue, data)
 html=html.replace('<!--COUNTRY_INDEX-->', ' <a href="/country-coverage.html" target="_blank" rel="noopener">Browse all 20-year windows</a> · <a href="/national-coverage.html" target="_blank" rel="noopener">Nationwide coverage</a>')
 code=code.replace('<h3>Regional comparisons</h3>', '<p><a href="/country-coverage.html" target="_blank" rel="noopener">Country coverage since 1880</a></p><h3>Regional comparisons</h3>')
 code=code.replace('<h3>Regional comparisons</h3>', '<p><a href="/additional-datasets.html" target="_blank" rel="noopener">Additional census datasets</a> · Research tables and 15 under review</p><h3>Regional comparisons</h3>')
 # A Vercel function handles /updates.xml after each completed calendar day.
 api=root.parent/'api'
 api.mkdir(parents=True,exist_ok=True)
 (api/'digest.mjs').write_text(updates.function(log))
 import web_assets
 html=web_assets.manifest(root,html,data,modern)
 html=html.replace('<body>','<body data-home>')
 icons.publish(root)
 html=html.replace('</head>',icons.browser_tags()+'\n</head>')
 for origin,dest in [('../Research-notes.md','research-notes.md'),('../European-source-guide.md','european-source-guide.md'),('census-coverage.csv','census-coverage.csv'),('research/coverage-change.csv','coverage-change.csv'),('research/stable-areas.csv','stable-areas.csv'),('research/historic-stability.csv','historic-stability.csv'),('linked-returns.csv','linked-returns.csv'),('historic-border-sources.csv','historic-border-sources.csv'),('boundary-fit.csv','boundary-fit.csv'),('coverage-flags.csv','coverage-flags.csv'),('croatia-1900.csv','croatia-1900.csv'),('hungary-1900.csv','hungary-1900.csv'),('hungary-interwar.csv','hungary-interwar.csv'),('hungary-cities-1941.csv','hungary-cities-1941.csv'),('Transylvania-1910-1920.csv','transylvania-1910-1920.csv')]:
  shutil.copyfile(origin,root/dest)

 packed=''
 f=root/'index.html'
else:
 html=html.replace('</head>',icons.offline_tag()+'\n</head>')
 string=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf-8')
 payload=struct.pack('<III',len(string),0,len(modern))+string+modern
 compressed=gzip.compress(payload,compresslevel=7,mtime=0)
 packed=base64.b64encode(compressed).decode()
 f=Path(sys.argv[1]) if len(sys.argv)>1 else Path('../index.html')
out=html.replace('/*DATA*/',packed).replace('/*STYLE*/',css).replace('/*CODE*/',code)
f.write_text(out)
print(f.stat().st_size,'bytes')
