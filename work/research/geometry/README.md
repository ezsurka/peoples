# Additional census boundaries

The web and offline builds read the compiled files under `research/map`. Rebuilding a release needs no map downloads. For the census returns see [the catalogue](../README.md). [The published notes](../../../Research-notes.md#census-boundaries-added-across-the-atlas) explain which areas are approximations.

## Rebuilding the boundary files

Run these commands from `work` with NumPy, Shapely 2.1 or later, SciPy, pyproj and pyshp. Set DATA to the atlas source-data directory, DISTRICTS to the RIstat GeoPackage and SORVI to the sorvi source archive.

```sh
python3 research/geometry/serbia.py "$DATA"
python3 research/geometry/empire.py "$DISTRICTS"
python3 research/geometry/finland.py "$DISTRICTS" "$SORVI"
python3 research/geometry/districts.py "$DATA"
python3 research/geometry/regions.py "$DATA"
python3 research/geometry/galicia.py "$DATA"
python3 research/geometry/croatia.py
python3 research/geometry/comparisons.py
```

The last step reads the reference inventories and the current modern-border repairs. It writes [the whole-unit crosswalk](../map/comparison-links.csv) and the dissolved outlines in `comparisons.json.gz`. The overlap column measures the fraction of a unit inside its candidate reference on an equal-area cylinder. Where the source supplies a parent code, that code takes priority. The Finnish island matches use spellings in the 1880 register. The script keeps border repairs out of the statistical denominator.

The atlas applies the crosswalk after assigning the individual census tiles. For Serbia the 1900 districts supply the groups. The separate capital and district share one modern reference, and Vojvodina retains its municipal series. Both the original statistical returns and the original local drawings remain available under Tiles. Isolated alternative inventories such as the Yugoslav federal tables keep their own scale.

All map files are compiled on the atlas grid. Shared boundaries are traced once. For the supplemental tables, each edition has a source-row crosswalk, one local unit per row and at most one comparison owner per unit. The compiler checks the new polygon layers for overlaps. `research/integrate.py` checks the entire source roster during every build. The pre-existing Finnish register grid is referenced by ID.

- The [1902 plate](https://www.cacakmuzej.org.rs/files/nmcacak_zbornik_38.pdf#page=180) supplies Serbia's interior divisions. The modern Serbian exterior comes from World Polygons 11.4. The build reserves the GISta settlement and commune cells in Vojvodina from `built/detail.json` and `built/prov.json` before drawing the southern districts. The [statistical office](https://publikacije.stat.gov.rs/G1953/Pdf/G19534002.pdf#page=20) records the district chronology. The plate marks the capital with a symbol. Its small outline is an approximation and all eight city returns share it.
- Gijs Kessler and Andrei Markevich, [Electronic Repository of Russian Historical Statistics, Russian Empire Historical GIS Maps (1897)](https://doi.org/10.34894/NQOASN). [Districts](https://dataverse.nl/api/access/datafile/685152) SHA-256 `063ffa41856ac5bbbe44d1c2f0d023574fb315f612fef58210f0f34e9254260a`. In addition to normalized province and county matches the generator lists spelling variants by source row and groups three districts each for the Stavropol nomadic territories and the Turukhansk subdivisions. All 768 component districts are used once across 764 reporting areas. The province layer for Finland uses the same archive.
- FinnONTO Consortium, [Finnish historical places](http://www.seco.tkk.fi/projects/finnonto/), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The Petsamo polygon is in the [sorvi archive](https://github.com/ropengov/sorvi/archive/65a9a2c57dac4fe54cbbdc695cfa34f180229932.zip) under `data-raw/sapo-generation-polygons-1927.ttl`.
- The [1926 Bulgarian map](https://geography.bg/images/JBGS/vol1_1933/JBGS_vol1_Razboynikov_A.pdf#page=16) supplies the subdivisions combined into 16 districts. The [Slovak administrative map](https://www.samospravnekraje.sk/wp-content/uploads/2023/11/20-ROKOV-SAMOSPRAVNYCH-KRAJOV-SLOVENSKU-2001-%E2%80%93-2021.pdf#page=40) supplies 36 district outlines around the two separate cities. The control points are ordered by the census rosters. Edge files encode the final three digits as the vertical pixel coordinate. The four letter prefixes extend an edge beyond the map frame.
- The Serbian and Bulgarian drawings use the same modern boundaries as the main atlas, from `earth/modern.gpkg` prepared by `modern.py`. The generalized outlines can extend beyond the historical enumeration. Eurostat GISCO LAU 2021 © EuroGeographics and geoBoundaries provide the reference grids from the atlas archives `v9/lau21.zip` and `v23/raw`. The two independent Yugoslav footprints reflect the changing census roster around Trieste. The comparison editions open separately so they never duplicate the settlement maps.
- The [Galician crosswalk](../map/galicia-links.csv) joins each point to the 1910 cadastral polygon containing it. The generator reads the same Ostafin et al. files `east/gal9.zip` and `east/gal10.zip` as `local_areas.py`. Multiple 1900 returns can share a cadastral unit. The [Croatian register](../../croatia-1900.csv) retains the printed rows. Five entries share three generalized blocks constructed from remaining GISta polygons. No single historic area receives a block covering multiple comparison areas.
- [Other local links](../map/settlement-links.csv) list census, place, unit and method. The method records whether the point falls inside the unit, municipal membership was used for a border or coastal point, or a district split required a common footprint. [District settlements](../map/district-settlements.csv) are candidates from the unique municipal polygon enclosing the location within the same country. The map checks containment again in both the reporting district and the later polygon. A later census match takes priority. The 20% reporting-land threshold applies after aggregation.

## Verification

Run the normal release audit and build, then run `python3 research/test_map.py ../index.html`, `python3 research/test_serbia.py ../index.html`, `python3 test_settlement_links.py ../index.html` and `python3 view_audit.py ../index.html /tmp/atlas-audit` with Playwright Chromium installed. The first test checks every control total and source-row identity in all three views. The second uses the map controls and a mobile direct link. The last checks every census question as well as the automatic map and records which grids supply the observations.

## Czech district censuses

Run `python3 -m research.geometry.czechia "$DATA" "$CACHE"` with xlrd in addition to the GIS dependencies. Use an empty cache to download the public GeoJSON and 1991 control workbook. The program reports the SHA-256 of every input, checks district totals and region totals, aligns the national perimeter, checks overlap and writes the compact CSV and outlines to `research/map`. The builds and browser audit use these committed files without external requests. See [source acknowledgements and differences](../../../Research-notes.md#czech-district-censuses).

The district layers are 4, 6, 7, 9 and 10 of the [URRlab feature service](https://services1.arcgis.com/LPm07959azIAvFRD/arcgis/rest/services/urrlab_historicky_gis_cesko/FeatureServer). Layers 13, 14, 16 and 17 supply the postwar regional checks. The code identifies records by the dated NAKI code. In the CSV, blank fields belong to a different edition. Only populated columns form the breakdown. The source definitions are in the [metadata workbook](https://www.arcgis.com/sharing/rest/content/items/c2f19cd1146747a9a8daf5b900e7747b/data).

Run `python3 -m research.geometry.check_czechia "$DATA"` to reproduce the land percentages and verify all markers on their dated grids. Run `python3 test_czechia.py http://127.0.0.1:8090/` on a fresh build to check the Coverage route, census dates, shifted windows and both boundary modes.

## Bulgarian district census of 1956

Run `python3 -m research.geometry.bulgaria_1956 "$DATA" "$CACHE"` from the work directory. The script downloads the district and town tables and the period boundaries into the cache. It uses the atlas's existing Bulgarian register for the town coordinates. The [source review](../../../Research-notes.md#bulgaria-in-1956) explains the country and district controls, city links and geography limitations.

The [district rows](../map/bulgaria1956.csv) count rows from the first header of the district table. The [town crosswalk](../map/bulgaria1956-cities.csv) counts original HTML lines in the detailed table, following the original town import. The code checks names, all categories and containment after simplifying the polygons. Refreshing from the same raw files must reproduce all three committed files, including the compressed boundaries.

## Turkish census of 1927

Run `python3 -m research.geometry.thrace_1927 "$DATA" "$CACHE"` from the work directory with an existing cache directory. The [country table](../map/turkey1927.csv) uses the [Population Statistics language transcription](https://pop-stat.mashke.org/turkey-lang1927.htm), SHA-256 `b903d92dd93b94ee800f6e7659c13fd913d69195d1ec4e45b9dfc5a0f7614edc`. See [the census notes](../../../Research-notes.md#east-thrace-in-1927) for the geographic crosswalk. The [scanned census](https://kentstratejileri.com/wp-content/uploads/2023/10/28-tesrinievvel-1927-umumi-nufus-tahriri.pdf) has SHA-256 `176a9ea1ee8fefec8c57b174c79ba7da83f77b839640d7d5062a5151222ff6a8`. Table IV gives the two sexes separately.

Use the same Eurostat GISCO NUTS 3 2010 and LSIB downloads as Austria. © EuroGeographics for the administrative boundaries. Use the complete country outline, retaining GISCO lake holes. Split İstanbul and Çanakkale into their mainland European and remaining parts. Of 83 resulting polygons, 82 contain a district seat. Leave Yalova blank. Check overlap, edge topology, national land coverage and seat containment after packing. The outlines are approximate comparison areas.

Coordinates come from [GeoNames TR](https://download.geonames.org/export/dump/TR.zip) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original ZIP has SHA-256 `41fdf22ebeb689bf9c7359e10a8d8304f38fe29a7e5b0952dd62d163bf45ef2a`. The [district list](../map/turkey1927-seats.csv) records the exact IDs. Every point must fall inside its assigned polygon. Three coastal seats, Eceabat, Gelibolu and Tekirdağ, are outside the simplified preview coastline. The selected edition therefore retains the verified roster as a unit. Run `python3 test_thrace.py http://127.0.0.1:8090/` to check Coverage links, both display widths, selection and every language count.
