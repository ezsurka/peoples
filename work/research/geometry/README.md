# Additional census boundaries

The web and offline builds read the compiled files under `research/map`. Rebuilding a release needs no map downloads. For the census returns see [the catalogue](../README.md). [The published notes](../../../Research-notes.md#census-boundaries-added-across-the-atlas) explain which areas are approximations.

## Railway linework

The map uses the compiled [railways.json](../../built/railways.json). From `work/`, use `python3 -B -m research.geometry.railways "$DATA/railways"` to rebuild from the files below. Use the same raw data directory as the map extent build, including `$DATA/earth/ne_10m_admin_0_countries` and `$DATA/histogis.zip`. The command also reads `built/modern.bin` and `built/west.json`. Web and offline releases contain the compiled linework and make no railway service requests.

| Input | Snapshot | SHA-256 |
|---|---|---|
| [RShapes.geojson](https://icr.ethz.ch/data/rshapes/RShapes.geojson) | RShapes 1.0, 20,661 features | `c1e52458c7b325153ce079d0d4f3a129fd3549ed21cb8cfce67bb8bf031fde68` |
| `gista/vasutvonal.shp` | [GISta, EPSG:3857](https://gistory.hu/docs/1_MO-HOR_Shp/1_MO-HOR_Shp_EPSG3857/), 846 railway features | `f435db4d973496b074505a415205c5688a4676680cda0111d3d8bd20a0a8b7a8` |
| `gista/vasutvonal.dbf` | Section identifiers | `3e90a778738ea8d84411824aae6739dfaabfc29062200723a46430f99e3717ab` |
| `gista/vasutallomas.shp` | Optional station check, 2,995 points | `154fb67bc76e5aeef12e8422e0dc39dcb154d1b05151eacd9095ced8b4f89215` |
| `gista/MO_Megye.shp` | 63 historic counties | `8e291d065a084d08ac3ee49681d99258ce5ce5f94c2c9dba503f5972dbe04b3a` |
| `gista/HR_Megye.shp` | 8 historic counties | `328b241f5f73a7a502b8b58268ba87b0baa5719c04c3add410618f28b624a330` |
| [italy.json](https://services.arcgis.com/PHrUCWXcVq4HQRPl/arcgis/rest/services/Italian_railway_development/FeatureServer/0/query?where=1%3D1&outFields=OID%2CYearConstruction%2CCodeExcel%2CTRUNK%2CMAINLIGHT%2CSTANDNARROW&returnGeometry=true&outSR=3857&f=json) | Ciccarelli and Groote, ItalyRailways, 1,059 features | `ac9dabf4bb73eb50163d74023ad8f27e6255166e7f81a65330cd58d6491536bc` |
| `ohm.json` | [OpenHistoricalMap Overpass](https://overpass-api.openhistoricalmap.org/api/interpreter), 2027-01-01 11:24:13 UTC, 36,781 ways | `1fe01a30368dc785aab629f10e37b5907e89d41cbfe382b6986994f3784d61f3` |

Keep the matching SHX and DBF files for all three GISta layers. The [section catalogue](https://gistory.hu/docs/6_vasuti_alapterkep_hasznalata_honlapra/) lists 848 entries. Use the 846 actual line features, preserving the five multipart records and the identifiers in the DBF. Do not generate missing routes from names. Use the union of the county exteriors to retire the European drawing from 1917. Earlier periods keep the dated routes. The atlas never assigns the full timetable to an earlier year.

The [Italian network](https://data.mendeley.com/datasets/rjwccjgy7z/1) replaces European routes dated through 1913 inside its footprint. Keep both main and light lines, including narrow gauge. Omit the 216 modelled access links without a construction year. The footprint uses Natural Earth Italy including enclaves, a 0.08° coastal margin for imprecise offshore lines, and excludes neighbouring countries and the HistoGIS 9950 empire. Neither national survey clips the other's linework. Later RShapes additions retain their dates. Keep cross-border paths split at the survey edge without drawing presumed connections.

For a new snapshot send the `OHM_QUERY` in [railways.py](railways.py) to the Overpass endpoint as the `data` parameter. The service changes over time. Retain the original response and record the time and checksum. Treat a partial response as an error. Recheck the date split when updating any input.

The import uses the RShapes year through 1921. Before 1922 an OpenHistoricalMap way qualifies only when its middle vertex lies in the England and Wales footprint missing from RShapes. Later ways can occur anywhere on the atlas. Only railways without a service tag qualify. The script checks calendar dates, omits open-ended or uncertain dates and uses the later bound of a documented range. It excludes future years, unresolved date corrections and incompatible licenses. An end date cannot supply a missing build date.

Each path starts with `[since, source, until]`. A cutoff includes the path when it reaches `since` and precedes `until`, or indefinitely from `since` if `until` is zero. These limits record source availability and replacement. Positive integers identify RShapes lines, negative integers identify OpenHistoricalMap ways, `G` prefixes GISta section IDs and `I` prefixes Italian OIDs. Alternating x and y deltas follow from zero in 1/10,000 of a projected degree. Each path starts a separate stroke.

Only RShapes receives a nine-sample moving average along each path. The radius tapers from at most 140 grid units to zero at either endpoint. Those paths are simplified to eight grid units before splitting. The final encoding simplifies all paths at 2.5 grid units. Run `python3 -B test_railways.py ../index.html` on a fresh build to check dates, replacement, tie spacing and export credits. See [credits and reuse terms](../../../Research-notes.md#railways).

Add `"$DATA/railways"` as the second test argument to rebuild in memory, check both survey interiors for residual European linework and compare station offsets with the original GISta lines. The 2,994 station features include 2,995 points. Of these, 2,987 lie within five grid units of both the published and compiled routes. The eight exceptions already present in GISta are Kőbánya felső, Szentmártonkáta, Pancsova, Bosnjaci, Zupanje Szávapart, Kalodva, Deményháza and Nyárádremete. No lines were added to reach them. Station agreement checks the transfer of the survey into the atlas. It cannot establish the historical accuracy of the survey itself.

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

## Bessarabia in 1930

Run `python3 -m research.geometry.bessarabia_1930 "$DATA" "$CACHE"` with the same atlas input root used for the other districts. The importer uses openpyxl, pyshp and Shapely. The [Ethnodoc workbook and CSV](https://lambda.ios-regensburg.de/dataset/ethnodoc-md-1930-1) contain the same counts. Use the workbook for Romanian spelling. Rows 13 through 29 at intervals of two contain the nine counties. Row 10 is the control. Compare all 20 counts with the regional history record during the build.

| Cached source | SHA-256 |
|---|---|
| mda1930.xlsx | `a1740e944bcfcaf90ba159a537297c8d8a5d7642ac22cabb36e3a8fa4078e197` |
| mda1930.csv | `f255466ae0af55e84703b95ce451f2ec730009ada5c02369d52dbc8ea26b14aa` |
| judete1930.zip | `1fa139f91657333318432f761f5283b94596f7483f68dc8acc6cf4d822381c33` |

Select the nine counties under CHIŞINĂU in [Andrei Nacu’s WGS84 file](https://geo-spatial.org/vechi/file_download/29417), [geo-spatial.org](https://geo-spatial.org/vechi/download/romania-limitele-administrative-ale-jude-elor-interbelice-1930). Join on normalized county names. The [adapted outlines](../map/bessarabia1930.json.gz) retain [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Simplify the shared edges together, test the partition after decoding and compare the entire union with the input in equal area. The symmetric difference is about 0.00022%. Modern Moldova is used only to measure the share of each county inside the focus area. Both map editions use identical geometry. Run `python3 test_bessarabia.py http://127.0.0.1:8090/` to check the original coordinates and category counts in the browser.

## Turkish provinces from 1945 to 1965

To regenerate the tabulations, cache the six HTML sources with the original filenames in [turkey.csv](../map/turkey.csv). Include [turkey-census1965.htm](https://pop-stat.mashke.org/turkey-census1965.htm), SHA-256 `9be0b570673e13091f063b9880f7eba6b348de128f7703b11be57fd02ed22dae`. Run `python3 -m research.geometry.turkish_tables "$CACHE"`. The [1965 register](../map/turkey1965-population.csv.gz) keeps every row including headings. Its parent column links each settlement to its reporting area. All 38,547 numeric entries reproduce their respective controls. The 637 districts, 67 provinces and country row each give 31,391,421 when counted at a single level.

Download [geoBoundaries TUR ADM2](https://www.geoboundaries.org/api/current/gbOpen/TUR/ADM2/), [simplified GeoJSON](https://www.geoboundaries.org/data/snapshots/64c2d8ecd0fe8481558ab931dbeeb8a5f74353ee79406e3b10576d22fb4e03ed/gbOpen/TUR/ADM2/geoBoundaries-TUR-ADM2_simplified.geojson), as districts.geojson. Use SHA-256 `eb616c700a4fc42714188d62b71904dbe1d0fcfb16bccebc8aa37dc50c32fe2b`. Run `python3 -m research.geometry.turkish_provinces "$CACHE" "$DATA"`. The [adapted boundaries](../map/turkish-provinces.json.gz) and [district assignments](turkish-districts.csv) credit © OpenStreetMap contributors via OSM Boundaries and geoBoundaries under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

The 999 geographic features include nine small islands with no province label. Preserve those features in the register. Use the other 990 features to build the internal edges. The national perimeter supplies coastal detail. Each polygon face has one owner. The atlas uses Türkiye’s full perimeter including the territory beyond 43° E. After packing, all three partitions pass the shared-edge and non-overlap checks. Their symmetric differences from the reference land lie below 0.0002% in equal area. This measures the national perimeter fit. It cannot certify exact historical district lines.

Use the [1965 census roster](https://pop-stat.mashke.org/turkey-census1965.htm), [administrative history](https://www.statoids.com/utr.html) and [IPUMS summary of later changes](https://international.ipums.org/international-action/variables/GEO1_TR) for district assignments. The map uses only the openly available district shapes and the atlas land mask. Every named 1965 district has a name or documented successor under the expected province. The central districts appear as Merkez. The [transformation](turkish_provinces.py) lists the exceptions and spelling changes.

- **1960 and 1965** use 67 provinces. Reverse the later splits, assigning districts from mixed successor provinces individually. For example, Gercüş and Hasankeyf count with Mardin and the other Batman districts with Siirt. See the [1990 administrative law](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc073/kanuntbmmc07303647.pdf).
- **1955** follows the [1954 reorganization](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc037/kanuntbmmc03706429.pdf) of Kırşehir and Nevşehir. Kaman belongs to Ankara, Çiçekdağı to Yozgat and the Kırşehir city area to Nevşehir.
- **1945 and 1950** share an approximate grid of 63 provinces. Undo the later creation of Uşak, Adıyaman, Sakarya and Nevşehir. Eşme belonged to Manisa and Ürgüp to Kayseri.
- **1935** predates the [five new provinces](https://www5.tbmm.gov.tr/tutanaklar/KANUNLAR_KARARLAR/kanuntbmmc016/kanuntbmmc01602885.pdf) and Hatay’s inclusion. The complete language table is available separately. No current boundary substitutes for this frontier.

Run `python3 test_turkish_provinces.py http://127.0.0.1:8090/` to check every language count against its source province, select the two eastern test locations and verify the decade and 20-year choices.
