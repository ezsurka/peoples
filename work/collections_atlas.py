"""Assemble the independent processed sources for the browser and release audits.
No geospatial or scientific packages are required to rebuild a release.
"""


def supplements(data):
    main=data['official']
    for key in ('regional','new_tables'):
        extra=data.pop(key)
        # Bulgaria's full 2011 inventory is simplified as a single layer
        # including the previously missing cells, preserving shared edges.
        for uid in main['tiles'].keys() & extra['tiles'].keys():
            assert uid.startswith('UBG11_') and main['tiles'][uid][3:6]==extra['tiles'][uid][3:6]
        main['tiles'].update(extra['tiles'])
        for unit,geometry in extra.get('hrTiles',{}).items():
            assert unit not in main['tiles']
            main['tiles'][unit]=geometry
        # A reported place can have the same name as a village in
        # another county. Retire the obsolete link before adding its
        # replacement, even when both refer to the same table.
        for pid,src,_ in extra.get('withdraw',[]):
            main['links'].get(pid,{}).pop(src,None)
        for pid,sources in extra['links'].items():
            record=main['links'].setdefault(pid,{})
            assert not sources.keys() & record.keys()
            record.update(sources)
        if 'census' in extra:
            assert not extra['ext'].keys() & data['ext'].keys()
            data['hrUnions']=extra['hrUnions']
            data['greekParents']=extra['greekParents']
            data['municipal']=extra['municipal']
            data['municipalGroups']={}
            for child,parent in extra['owners'].items():
                data['municipalGroups'].setdefault(parent,[]).append(child)
            # Link pre-split point lists to the coarser period unit.
            for sources in main['links'].values():
                for src,ref in sources.items():
                    # A published city must not be assigned to only
                    # the central district. The 1948/53 committees also
                    # report on a larger territory than a single village.
                    if ref[0].startswith(('URS21_','USK21_')) or src in ('+MK1948N','+MK1953N'):
                        ref[0]=extra['owners'].get(ref[0],ref[0])
                    elif src.startswith('+MK'):
                        ref[0]=extra['skopje'].get(ref[0],ref[0])
                    elif src.startswith('+BA') and src[3:7]!='2013' or src.startswith('+ME') and src[3:7]<'2013':
                        ref[0]=extra['owners'].get(ref[0],ref[0])
            for unit,name in extra['unitNames'].items():
                main['tiles'][unit][0]=name
            for unit,pid in extra['municipal'].items():
                main['tiles'][unit][6]=pid
            # Remove individual ward lines only when their city subtotal
            # has been checked against *all* wards, group by group.
            replaced={(src,i) for src,start,end in extra['replaced']for i in range(start,end+1)}
            withdraw={(pid,src):line for pid,src,line in extra['withdraw']}
            for pid,src,prior,dest in extra['relink']:
                refs=main['links'].setdefault(pid,{})
                assert refs.get(src,[None])[0]==prior and dest in main['tiles']
                refs[src]=[dest,'municipality']
            amended=set()
            for place in data['census']:
                pid=place[6]
                if any(r[0] in (1948,1953) for r in place[5]):
                    place[5]=[r for r in place[5] if not (r[2].startswith('+') and (r[2],r[5]) in replaced)]
                if any((pid,r[2]) in withdraw for r in place[5]):
                    keep=[]
                    for row in place[5]:
                        ref=(pid,row[2])
                        if ref not in withdraw:
                            keep.append(row)
                            continue
                        assert row[5]==withdraw.pop(ref)
                    place[5]=keep
                if pid in extra['amendments']:
                    for row in extra['amendments'][pid]:
                        assert not any(r[:2]==row[:2]for r in place[5])
                        place[5].append(row)
                    place[5].sort(key=lambda r:(r[0],r[1]=='L'))
                    amended.add(pid)
            assert not withdraw and amended==extra['amendments'].keys()
            # The municipality beneath a marker can belong to a different
            # enumeration. Use the reporting council for the separate 2004
            # table. Keep the 35 Moldovan district totals intact.
            areas = {v[0]:k for k,v in main['tiles'].items() if v[4]=='MD'}
            for p in data['census']:
                link = main['links'].get(p[6],{}).get('wPMR04')
                if link and link[0] in data['municipal']:
                    r, = [r for r in p[5] if r[2]=='wPMR04']
                    council = r[6].split(' · ')[-1]
                    assert council in ('Бендерский городской совет','Тираспольский городской совет',
                                       'Слободзейский район','Дубоссарский район')
                    target = areas['Bender' if council=='Бендерский городской совет' else 'Transnistria']
                    assert target not in data['municipal']
                    link[:] = [target, 'council']
            for p in data['census']:
                if p[6] not in extra['moves']:continue
                previous=p[6]
                p[6],p[3],p[4],unit=extra['moves'][previous]
                assert p[6] not in main['links'] and unit in main['tiles']
                refs=main['links'].pop(previous)
                for k,ref in refs.items():
                    tile=main['tiles'][ref[0]]
                    if tile[6]==previous:tile[6]=None
                    refs[k]=[unit,'inside']
                main['links'][p[6]]=refs
            valid=[p for p in data['census'] if p[5]]
            retired={p[6]for p in data['census'] if not p[5]}-{p[6]for p in extra['census']}
            for tile in main['tiles'].values():
                if tile[6] in retired:tile[6]=None
            # All Albanian observations now link to INSTAT geographies.
            # Remove former GISCO proxies, so no search or area lookup
            # can accidentally recover an overlapping municipality.
            for k in [k for k in main['tiles'] if k.startswith('UAL21_')]:
                del main['tiles'][k]
            data['census']=valid+extra['census']
            data['ext'].update(extra['ext'])
            data['extraLabels'].update(extra['labels'])
    reconcile_villages(data)
    if 'west' in data:
        attach_west(data,data.pop('west'))


def reconcile_villages(data):
    """Apply the published Romanian village headings before scoring grids.

    These five 2011 village counts agree with the Varga village series and
    their commune headings disagree with a point-in-polygon fallback. The
    original IDs remain stable for the source series, including Rișca. Its
    municipal total is a separate observation under a separate ID.
    """
    refs=data['official']['links']
    targets=data['spatial']['targets']
    records={p[6]:p for p in data['census']}
    # Varga, Timiș p. 67. Belsőmajor separated from Rudna. The early
    # Fodorház counts have a different footprint and no census in common.
    original=records['M4805003']
    assert original[1]=='Fodorház' and 'RO680333' not in records
    later=[r for r in original[5] if r[0]>=1941]
    assert later[0][3]==874 and all(r[2] in refs['M4805003'] for r in later)
    records['RO680333']=['Crai Nou','Belsőmajor','Timiș',21.0003,45.48822,later,'RO680333','680333']
    data['census'].append(records['RO680333'])
    original[0],original[1],original[7]='Fodorház','',''
    original[5]=[r for r in original[5] if r[0]<1941]
    refs['RO680333']=refs.pop('M4805003')
    targets['RO680333']='M4805012'
    # County PDFs, pp. 131, 72, 7, 75 and 67 respectively. Verify the
    # village-level 2002 and 2011 fingerprints before changing any link.
    for pid,old,new,n2002,n2011 in (
        ('RO668838','60026','59238',1061,902),
        ('RO663609','35312','34618',342,319),
        ('RO665085','40438','40303',212,594),
        ('RO663325','22166','85788',8,3),
        ('RO680333','159400','157317',523,453)
    ):
        p=records[pid]
        assert p[6]==pid and [r[3] for r in p[5] if r[0] in (2002,2011) and r[1]=='N']==[n2002,n2011]
        assert 'URO21_'+new in data['official']['tiles']
        for src,ref in refs[pid].items():
            assert ref==['URO21_'+old,'inside'] and any(r[2]==src for r in p[5])
            refs[pid][src]=['URO21_'+new,'parent']
    # Roska is GeoNames 668842, not the similarly named quarter 668838.
    seat=records['RO668842']
    p=records['RO668838']
    assert p[1]=='Roska' and seat[0]=='Râșca' and seat[7]=='668842'
    p[3:5]=seat[3:5]
    p[7]=seat[7]
    targets[p[6]]=targets[seat[6]]
    # GeoNames 663609 has the right SIRUTA parent but the coordinates of
    # Valea Mare in Urmeniș. Use OSM node 9069875414 in Șanț instead.
    records['RO663609'][3:5]=[24.94898,47.46583]
    targets['RO663609']='M5004012'


def attach_west(data,western):
    official=data['official']
    for src,dest in [('tiles',official['tiles']),('links',official['links']),
                     ('ext',data['ext']),('labels',data['extraLabels']),('titles',data['tableTitles'])]:
        assert not dest.keys() & western[src].keys()
        dest.update(western[src])
    for k in ('units','owners'):
        assert not data['fixed'][k].keys() & western['fixed'][k].keys()
        data['fixed'][k].update(western['fixed'][k])
    data['census'].extend(western['census'])
    official['vintages']=western['vintages']
    official['unions']=western['unions']
    data['refinements']['calendars'].update(western['calendars'])
    for vintages in official['vintages'].values():
        delta_encode(dict(enumerate(vintages)))


def delta_encode(tiles):
    # Lossless integer deltas keep the complete local boundaries affordable
    # in the compressed single-file edition, including the Ukrainian councils.
    for tile in tiles.values():
        for poly in tile[-1]:
            for ring in poly:
                for i in range(len(ring)-1,1,-1):
                    ring[i]-=ring[i-2]
