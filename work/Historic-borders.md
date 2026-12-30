# Historical land borders

[Open the Carpathians in 1890](https://peoples-of-europe.vercel.app/#carpathians-1890-areas) · [Open the Danube in 1890](https://peoples-of-europe.vercel.app/#danube-1890-areas) · [Download the source inventory](https://peoples-of-europe.vercel.app/historic-border-sources.csv)

The dashed lines show a 31 December snapshot. The date on the map is authoritative. A time window can show the last census in that window, such as 1897 for 1890–1900. Choosing the featured 1890 map selects 1890 itself. Historical borders are an optional display layer. Only modern boundaries constrain the tiles.

## Reading the inventory

[The CSV](historic-border-sources.csv) covers all 137 historical dates in the atlas, including 1850, 1880, 1881 and every year from 1886 to 2019. Filter by the inclusive first and last year and select `draw` for the actual sources. Other rows record replaced or rejected lines. A partly replaced line has separate rows for the retained ends and the more detailed section. The two sources share endpoints. Source names and identifiers follow the publishers, including their spellings for historical states.

Lengths in kilometres follow the WGS84 ellipsoid. Vertex counts describe the source paths after extraction, before compression, display rounding or suppression of dashes near modern lines. A high count measures detail. It cannot establish positional accuracy, settle a territorial dispute or date every bend of a river. The renderer gives modern borders priority where the two paths coincide. The atlas has no historical overlay from 2020 onward.

## How sources were chosen

We checked the date, neighbouring states, physical extent, available geometry, provenance and terms of reuse. Only shared land borders or the identifiable land side of a published perimeter enter the overlay. At a change of sources, paths end at actual intersections. No new line joins nearby endpoints. Neither a modern river nor a census tile is used to infer a state boundary. Some independent datasets disagree at three-country junctions. Survey dates and limitations follow below.

### European states and Austria-Hungary

The [Austrian Academy of Sciences HistoGIS archive](https://github.com/acdh-oeaw/histogis-data/tree/60c7453a5ebbf276fe7af3f975f6db2b519c1f08) includes work by Antonia Dückelmann and Peter Paul Marckhgott-Sanabria, adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The atlas uses its dated state polygons for Europe, the German states and the German Empire. It intersects the exteriors of neighbours valid at the same year-end. Where the two source rings use different intermediate vertices between identical open endpoints, a complete published arc can be restored if both arcs are at most 0.4° long and their Hausdorff distance is at most 0.001°. The more detailed of the two arcs is retained.

The series supplies the 1850, 1880 and 1881 layers, plus European frontiers in 1886–1917 and surviving sections in 1918–1919. The postwar check requires the corresponding CShapes frontier to remain unchanged from 1917 for matched states. The code reconciles differences in the treatment of Bosnia and Herzegovina, Ottoman Bulgaria and Finland. The two [earlier](https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/9949) and [later](https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/9950) Austria-Hungary editions end before the 1918 snapshot. The [Serbian frontier](https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/10105) remains in place along the Sava and Danube for 1890.

Two original surveys provide extra detail on the eastern side. Each supplement uses the exterior of the source districts or counties before atlas processing. Both ends of the state frontier stay in HistoGIS. The middle follows the survey between the first and last crossings. The code checks the crossing count, continuity and absence of self-intersection. The state maps show the same path over the intervals below. The survey is reused as an approximation within each interval and may miss small adjustments.

- **Galicia facing Russia, 1880–1917.** [Ostafin, Troll, Ślusarek et al., version 3](https://doi.org/10.7910/DVN/PXDP41), CC BY. Dissolving the 83 political districts of 1910 yielded the same external perimeter as the 1857 districts and the 1910 cadastral municipalities within the numerical precision of the overlay. The substitution stops before Bukovina.
- **Hungary facing Romania, 1888–1917.** [GISta Hungarorum, OTKA K 111766](https://www.gistory.hu/g/en/gistory/otka), CC BY-NC. The land side of 63 counties in the 1910 survey supplies the Carpathian sector after the [1888 boundary agreement](https://net.jogtar.hu/ezer-ev-torveny?docid=88800014.TV). The original map scale was 1:400,000. The project reports positional differences of roughly 0.5–1 km. The earlier atlas snapshots retain HistoGIS throughout this stretch.

### Interwar Poland and Romania

- [Atlas Fontium 1921](https://data.atlasfontium.pl/layers/geonode:p_19210/metadata_detail) and [1931](https://data.atlasfontium.pl/layers/geonode:p_19310/metadata_detail), Institute of History of the Polish Academy of Sciences and Warsaw University of Technology, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The land perimeters of 276 and 283 districts are used for 1921–1925 and 1926–1937 respectively.
- [RoHGIS 1930](https://rohgis.ro/judete_plasi_1930/), Andrei Nacu and Cezar Buterez, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The perimeter of 71 counties is used for 1929–1938. When both sources apply, the more detailed Polish edge is used once. The Romanian line ends at the actual first and last crossings with that edge.

The coastal parts of the perimeters were removed at original shore vertices. Reuse requires the same neighbours and exactly the same geometry for every CShapes frontier of that country as in the survey year. This test catches changes recorded by CShapes. It cannot detect smaller changes omitted by that series, or differences between a census reference area and effective political control.

### Germany

[VG-Hist](https://gdz.bkg.bund.de/index.php/default/digitale-geodaten/verwaltungsgebiete/verwaltungsgebiete-historisch-vg-hist.html), © [BKG](https://www.bkg.bund.de) (2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), [Datenquellen](https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg-hist.pdf). The atlas selects the districts in force each 31 December, dissolves and reprojects them and extracts the shared boundary. It shows the Soviet and western occupation zones in 1945–1948 and divided Germany in 1949–1989. West Berlin from 1948 shows the administrative perimeter, which differs from the physical course of the Wall.

### Other borders and remaining limits

[CShapes 2.0](https://icr.ethz.ch/data/cshapes/) by Schvitz, Rüegger, Girardin, Cederman, Weidmann and Gleditsch (2022), adapted under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), supplies the Gleditsch and Ward year-end reference for 1886–2019 and remaining international lines. The 1920, 1939–1944 and 1990–2019 layers retain their previous geometry. Some wartime changes are missing, including Northern Transylvania in 1941. The atlas does not infer a replacement from settlement coverage.

Other candidates examined during this review included the following.

- The separate [CShapes-Europe](https://icr.ethz.ch/data/cshapes/) series had no higher vertex count on the matched pairs tested in 1886–2019. Eleven [Historical Basemaps](https://github.com/aourednik/historical-basemaps) snapshots from 1880 to 2010 provided generalized outlines or different snapshots. The 1900 comparison yielded about 1,650 shared-border vertices in the atlas frame.
- [Census Mosaic](https://mosaic.ipums.org/historical-gis-datafiles), [German Historical GIS](https://geo.nyu.edu/catalog/harvard-ghgis1914germanempire) and [Euratlas 1900](https://euratlas.net/shop/maps_gis/gis_1900.html) have access, pricing or redistribution conditions. This review could not establish permission to ship their full linework with the public and offline atlas.
- [World War II monthly maps](https://services6.arcgis.com/HvbabY0grzgZwGW1/ArcGIS/rest/services/WWII_Borders_April_1944/FeatureServer) require separate checks of effective control, year-end status and reuse rights. Scattered municipal changes and maps of military operations cannot supply a consistent international frontier on their own.

## Rebuilding and checking

The processed lines and inventory are in Git. For a geography rebuild, run `geo.py` from the research workspace with the normal modern boundary and physical map inputs. [historic_frontiers.py](historic_frontiers.py) pins the input versions. Keep the original [HistoGIS ZIP](https://github.com/acdh-oeaw/histogis-data/archive/60c7453a5ebbf276fe7af3f975f6db2b519c1f08.zip) at `histogis.zip`, the extracted [CShapes](https://icr.ethz.ch/data/cshapes/CShapes-2.0.zip) files in `earth/`, the GISta county shapefile in `sh/MO_Megye.*` and the Ostafin archive containing `13_GAL_1910_DP` at `east/gal8.zip`. Save these additional original downloads in `border-sources/`.

- [pl1921.geojson](https://data.atlasfontium.pl/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&typename=geonode%3Ap_19210&outputFormat=json&srs=EPSG%3A4326&srsName=EPSG%3A4326)
- [pl1931.geojson](https://data.atlasfontium.pl/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&typename=geonode%3Ap_19310&outputFormat=json&srs=EPSG%3A4326&srsName=EPSG%3A4326)
- [romania.gpkg](https://gitlab.com/m8ro/rohgis/-/raw/master/date_geografice/date_rohgis_v01.gpkg?ref_type=heads&inline=false)
- [vg-hist.zip](https://daten.gdz.bkg.bund.de/produkte/vg/vg-hist/aktuell/vg-hist.lamge.shape.gesamt.zip)

Publisher downloads can change. If a checksum changes, compare the edition, feature counts, projection, topology, dates and permissions before updating the checksum. The build preserves the detailed paths in `historicLines.json` and keeps the separate reduced `borders.json` for sampling. `audit.py` checks dates, sources and duplicate edges. `test_historic_detail.py` checks the mapped vertices and visible dashes on desktop and mobile. `test_dates.py` walks the timeline controls.
