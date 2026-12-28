"""Assemble the independent processed sources for the browser and release audits.
No geospatial or scientific packages are required to rebuild a release.
"""


def supplements(data):
    main=data['official']
    for key in ('regional','new_tables'):
        extra=data.pop(key)
        assert not main['tiles'].keys() & extra['tiles'].keys()
        main['tiles'].update(extra['tiles'])
        for pid,sources in extra['links'].items():
            record=main['links'].setdefault(pid,{})
            assert not sources.keys() & record.keys()
            record.update(sources)
        if 'census' in extra:
            assert not extra['ext'].keys() & data['ext'].keys()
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
            amended=set()
            for place in data['census']:
                pid=place[6]
                if any(r[0] in (1948,1953) for r in place[5]):
                    place[5]=[r for r in place[5] if not (r[2].startswith('+') and (r[2],r[5]) in replaced)]
                if pid in extra['amendments']:
                    for row in extra['amendments'][pid]:
                        assert not any(r[:2]==row[:2]for r in place[5])
                        place[5].append(row)
                    place[5].sort(key=lambda r:(r[0],r[1]=='L'))
                    amended.add(pid)
            assert amended==extra['amendments'].keys()
            # Seven PMR locations lie in districts covered by a different
            # 2004 enumeration. Retain the local observations only in Pies.
            for record in main['links'].values():
                if 'wPMR04' in record and record['wPMR04'][0] in data['municipal']:
                    del record['wPMR04']
            data['census']=[p for p in data['census'] if p[5]]+extra['census']
            data['ext'].update(extra['ext'])
            data['extraLabels'].update(extra['labels'])


def delta_encode(tiles):
    # Lossless integer deltas keep the complete local boundaries affordable
    # in the compressed single-file edition, including the Ukrainian councils.
    for tile in tiles.values():
        for poly in tile[-1]:
            for ring in poly:
                for i in range(len(ring)-1,1,-1):
                    ring[i]-=ring[i-2]
