# Peoples of Europe

[Sources](https://peoples-of-europe.vercel.app/#sources) · [Coverage](https://peoples-of-europe.vercel.app/#coverage) · [Update log](https://peoples-of-europe.vercel.app/#update-log) · [Subscribe by email](https://peoples-of-europe.vercel.app/#subscribe) · [Atom feed](https://peoples-of-europe.vercel.app/updates.xml)

Open the [live atlas](https://peoples-of-europe.vercel.app) or open **index.html** from the offline release in a recent browser. The offline map runs from a single file. It needs no server, accounts, API keys, analytics or remote tiles. The source links need internet access. DecompressionStream, Canvas 2D and a modern JavaScript engine are required.

The [Arad map guide](Arad-map-guide.html) and its figures document the earlier coverage study before census entries followed their local tiles. The guide compares four Historic Tiles windows from 1900 through the 1940s and three local Tiles maps. Open it locally after building the offline atlas to follow links into the map. The [coverage changes CSV](Historic-coverage-changes.csv) separates the effect of the 20% cutoff from other changes since the older 50% map (8ac8f70). Each row represents one historic area and census date. Striped displays add no population.

The 116 South Tyrolean municipal outlines come from the [2021 Eurostat GISCO local administrative units](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/local-administrative-units), [1:1 million scale](https://gisco-services.ec.europa.eu/distribution/v2/lau/shp/LAU_RG_01M_2021_3035.shp.zip). Each ISTAT municipality code links one outline to all six language surveys. The dotted line marks this modern reference geography. It cannot establish the exact historical boundary. [Noncommercial use](https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units). © EuroGeographics for the administrative boundaries.

[Eurostat GISCO](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units/local-administrative-units) supplies [2011](https://gisco-services.ec.europa.eu/distribution/v2/lau/shp/LAU_RG_01M_2011_3035.shp.zip) and [2021](https://gisco-services.ec.europa.eu/distribution/v2/lau/shp/LAU_RG_01M_2021_3035.shp.zip) Local Administrative Units at 1:1 million. © EuroGeographics for the administrative boundaries. For Latvia the atlas uses towns and parishes from the [State Land Service](https://data.gov.lv/dati/lv/dataset/administrativo-teritoriju-karte/resource/85aab9e3-a65a-42c0-ab8f-be249f96c58d) via [geoBoundaries](https://www.geoboundaries.org/api/current/gbOpen/LVA/ADM2/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The atlas projects and simplifies the geometry for display. It uses the original input polygons to check membership.

## Explore

**Map layers → Railways** shows the tracks documented by the end of the selected year or window. The 1910–1920 window includes lines through 1919, so it uses the 1917 network for the historic Kingdom of Hungary and Croatia-Slavonia. A single year of 1910 uses the earlier European map there. Italy uses a countrywide series dated 1839–1913. Zoom in to see the cross ties, or turn the layer off to hide it in the map and PNG exports. Routes are approximate. [Railway coverage](Research-notes.md#railways) is partial after 1921 and in England and Wales.

The atlas opens on former Austria-Hungary, modern Romania and Moldova, and the Balkans including Slovenia, Greece and its islands, and East Thrace. This area determines which census editions to include. If any reporting territory overlaps it, the atlas keeps the **whole edition**, including other provinces, questions and outlying units. A different census at the same place is evaluated separately.

**Go to region → Europe** shows the wider geographic background. **Atlas extent** returns to the focus area. The background shade and coastline give geographic context. Selected reporting areas and their click targets can extend beyond that background, particularly in the 1897 census.

The [map inventory](work/research/extent/map-coverage.csv) gives actual coverage for this edition. The [country search log](work/research/extent/national-search.md) lists gaps by window and the remaining checks on candidate datasets. The full European research collection, source descriptions, external references and older examples below include areas beyond this map.

[Türkiye in 1927](Research-notes.md#east-thrace-in-1927) has [391 district returns](work/research/map/turkey1927.csv) in Pie Charts and 82 approximate comparison areas in Tiles and Historic Tiles. The 21 mainland districts of East Thrace form a separately checked part of the national total.

[Bessarabia in 1930](Research-notes.md#bessarabia-in-1930) shows the whole of all nine historical counties, including their territory in Ukraine. The [full source returns](work/research/rosters/README.md) also preserve the original records from 16 earlier imports and the controls for interwar Poland and the Russian Empire.

[Turkish provinces, 1945–1965](Research-notes.md#turkish-provinces-from-1945-to-1965) adds all 326 provincial returns across five national censuses. [The complete tables](work/research/map/turkey.csv) include a sixth census in 1935 whose earlier boundaries still need verification.

[Soviet reporting areas, 1959–1989](Research-notes.md#soviet-reporting-areas-from-1959-to-1989) include all 706 regional rows across four national censuses. Ukraine has 26 territories each time. The Moldavian SSR has two in 1959 and 1970. The comparison outlines are approximate. [Source tables and checks](work/research/rosters/README.md#soviet-republics-and-regions) cover all republics.

The homepage opens **How to use the atlas**. **Load map** starts in **Tiles**. Other views load when selected. Choose a view or tool in the guide to open it directly. Clear **Show on startup** to go straight to the map on future visits in this browser. The **?** button below the zoom controls reopens the guide. Featured links, notifications, the offline file and the two separate census maps open directly.

Under **Go to region → Other maps**, open [Interwar Poland](https://peoples-of-europe.vercel.app/poland-1921-1931.html#districts-1931-historic) or [Trentino](https://peoples-of-europe.vercel.app/trentino-2001-2021.html#trentino-2021-historic). Both have their own timelines and use the same map controls. The 524 Polish and 32 Italian observations are separate from the main atlas totals. [Methods and limitations](Research-notes.md#two-focused-comparisons) explain why ten Polish areas lack a complete 1921 comparison and how Pozza and Vigo di Fassa are pooled. See the [Polish district table](work/Poland-1921-1931.csv) and [Trentino municipal table](work/Trentino-2001-2021.csv).

The [European source guide](European-source-guide.md) distinguishes available layers from further material for research. The [source catalogue](work/census-coverage.csv) tracks 813 series-year combinations. The [coverage review](work/coverage-flags.csv) lists 53 large changes for further checks. A flag can reflect a real change, a missing town, different census coverage or a change of question. See [the methods and credits](Research-notes.md#new-geography-and-verified-totals).

- [Czech districts in 1930](https://peoples-of-europe.vercel.app/#local-CZ-1930-1-areas) open 330 judicial districts. Explore 1950, 1961, 1980 and 1991 through Coverage. The [district checks](Research-notes.md#czech-district-censuses) explain the map selection and the one-person classification discrepancy in 1961.
- [Austria by state](https://peoplesofeurope.vercel.app/#austria-1971-areas) has 40 state returns across ten census years. The [coverage notes](Research-notes.md#austria-by-state-19201991) distinguish partial returns from the nine-state citizen counts in 1971, 1981 and 1991. The 1940s remain blank in the local views.
- [Croatia](https://peoples-of-europe.vercel.app/#croatia-2021-historic) uses 506 common areas in 2001, 2011 and 2021. Compare 546 municipal units in 2001 with 556 at the next two censuses. In 2011 Pie charts retain available settlements and the two area views use complete totals.
- [Vojvodina in 1931](https://peoples-of-europe.vercel.app/#vojvodina-1931-historic), [Prekmurje in 1941](https://peoples-of-europe.vercel.app/#prekmurje-1941-historic) and [Transcarpathia in 1941](https://peoples-of-europe.vercel.app/#transcarpathia-1941-historic) use finer local outlines. In **How this outline was drawn**, check how many tiles the census places occupy on each grid.
- [Borod in 1941](https://peoples-of-europe.vercel.app/#borod-1941-historic) combines five village boundaries and counts 7,008 people. [Dobrești](https://peoples-of-europe.vercel.app/#dobresti-1941-historic) uses eight polygons, including one without its own census return. The 1910 GISta map supplies the local boundaries.
- Compare three censuses in [England and Wales](https://peoples-of-europe.vercel.app/#england-2021-historic) or [Ireland](https://peoples-of-europe.vercel.app/#ireland-2011-historic). Select the two bars for 2011 and 2016 in Carlow Urban to see how dates share a single decade.
- [Albania, 2011](https://peoples-of-europe.vercel.app/#albania-2011-areas) covers all 373 communes and municipalities. [Historic Tiles](https://peoples-of-europe.vercel.app/#albania-2023-historic) compares the 12 counties in 2011 and 2023. The census language question changed between the two dates.
- [Osijek in 1900](https://peoples-of-europe.vercel.app/#osijek-1900-historic) includes 24,930 residents in the city and 34,070 across the fixed area. See the [complete Croatia-Slavonia census transcription](work/croatia-1900.csv).
- [Bulgaria in 2011](https://peoples-of-europe.vercel.app/#bulgaria-2011) has 5,114 located settlements. Compare the municipality totals in [Historic Tiles](https://peoples-of-europe.vercel.app/#bulgaria-2011-historic) with [2021](https://peoples-of-europe.vercel.app/#bulgaria-2021-historic).
- [Hunedoara, 1956](https://peoples-of-europe.vercel.app/#hunedoara-1956-historic) covers 38,330 residents on the municipal map. Switch to mother tongue for the smaller reporting area. [The data checks](Research-notes.md#checks-on-apparent-population-jumps) trace this and other abrupt changes to the underlying records.
- [Ukraine, 2001](https://peoples-of-europe.vercel.app/#ukraine-2001-areas) uses 29,186 Datatowel settlements alongside more detailed records in Transcarpathia. The [separate table](https://peoples-of-europe.vercel.app/#table-wUA01) includes 29,781 balanced returns across Ukraine. [Moldova, 2024](https://peoples-of-europe.vercel.app/#moldova-2024-historic) uses whole district and municipal totals in the area views.
- Compare [Sarajevo](https://peoples-of-europe.vercel.app/#bosnia-2013-historic), [Montenegro](https://peoples-of-europe.vercel.app/#montenegro-2023-historic), [Kosovo](https://peoples-of-europe.vercel.app/#kosovo-2024-areas) and [Belgrade](https://peoples-of-europe.vercel.app/#yugoslavia-1961-historic). Earlier urban returns sometimes span several modern municipalities.
- [Greece, 1928](https://peoples-of-europe.vercel.app/#greece-1928-areas) uses grouped prefecture totals. The local returns remain available in Pie charts. [Finland, 2025](https://peoples-of-europe.vercel.app/#finland-2025-areas) has 36 annual registered-language observations per municipality.

- **Data** opens **Sources**. Use **Update log** for releases or **Coverage** to compare 10- and 20-year periods. **Nationwide** uses the review of Austria, Slovenia, North Macedonia and Bulgaria. **New** marks a period that gained its first qualifying record in the 30 December 2026 additions. **All countries** also counts partial returns. Select **Pie charts**, **Tiles** or **Historic Tiles** to count the units that actually appear. Choose a cell for exact years, separate census tables and source links. [How to read the counts](Research-notes.md#what-appears-on-the-map).
- Choose **Regional history → Countries** for census totals at country or constituent level. The [country index](https://peoples-of-europe.vercel.app/country-coverage.html) links eight 20-year windows to the map and lists dates, questions and gaps. The [nationwide index](https://peoplesofeurope.vercel.app/national-coverage.html) compares 20-year and 10-year coverage for Austria, Slovenia, North Macedonia and Bulgaria. Select a circle to check its territory and population base. [Methods and sources](Research-notes.md#country-census-returns) explain how the country series stay separate from the local layers.
- Under **Countries**, switch to [Surveys](https://peoples-of-europe.vercel.app/#surveys-2020) for sample percentages. Explore first languages in [Andorra from 1995](https://peoples-of-europe.vercel.app/#survey-AD-1995), [ethnicity in Bosnia and Herzegovina](https://peoples-of-europe.vercel.app/#survey-BA-2023) or [weekly language use in Switzerland](https://peoples-of-europe.vercel.app/#survey-CH-2024). [Survey methods](Research-notes.md#country-surveys) explain who was interviewed and when multiple answers were possible.
- The default **10-year window** combines dates from the first year up to the start of the second. **1990–2000** covers 1990 through 1999. The latest matching year wins unless you focus a census by clicking its history bar or opening a named map. The chart and place playback keep your window width and alignment. Open the date beside the play button to choose **Single year**, **5 years**, **10 years** or **20 years**, adjust by one year or reset the alignment.
- [Hungary · 1900](https://peoples-of-europe.vercel.app/#hungary-1900-areas) opens the decade with Szeged selected. The [source notes](Research-notes.md#hungary-in-1900) describe 3,907 new returns, the [row transcription](work/hungary-1900.csv) and the borrowed 1910 outlines.
- [Hungary · 1920](https://peoples-of-europe.vercel.app/#hungary-1920-areas) and [Hungary · 1930](https://peoples-of-europe.vercel.app/#hungary-1930-areas) open on Makó. The [interwar source notes](Research-notes.md#hungary-in-1920-and-1930) explain coverage and link to both scans.
- [Hungary · 1941](https://peoples-of-europe.vercel.app/#hungary-1941-areas) opens Szeged’s provisional city returns. [Hungary · 1960 to 1990](https://peoples-of-europe.vercel.app/#hungary-1960-areas) opens Békés County. See [the coverage notes](Research-notes.md#hungarian-counties-and-capital) for the 1970 grouping and national totals.
- Try **Western Balkans · 1991** and select Sarajevo. Compare **Galicia · 1900** and **Czech lands · 1910** for the Austrian language tables. **Map layers → Austrian lands** switches between detail with district fallback and the original district view.

- In the region menu choose **Transylvania · 1992** or **Austria-Hungary · 1910**. The featured maps set the date and view. The ordinary region entries keep the current year.
- Drag to pan, zoom with the wheel or pinch, and select any symbol. At close zoom the atlas shows small villages and early Hungarian boundaries. Search without accents or use a historical name such as Kolozsvár, Nagyvárad or Pozsony.
- Scroll on the timeline, drag the year, or use the arrow keys. The bars for 5-, 10- and 20-year windows show their start year. The full range appears on the left and on hover. Dots mark individual years. The main timeline skips dates without data in the map view. The test uses visible points, filled polygons or regional grid cells, depending on the view. Panning keeps your current date and updates the available steps. The large play button plays those steps. The small one in **Through time** follows the selected place. The bars are ordered by available censuses and spaced equally. A missing year remains missing. Each place uses a fixed stacking order in the chart, based on the highest share recorded for each group across that place’s history. Hover over a band to see its value. Click a bar to choose that exact census. For example, switch to **%** in Cluj-Napoca and follow the red and gold bands from 1910 to 1992.
- In **Map layers**, switch measures where both are available. The layer selector also controls rivers and lakes, reference outlines and symbol size. Select a group in the legend to highlight its share.
- Open **Legend → Color blend** and uncheck groups to see the relative mix of the remaining groups in Tiles, Historic Tiles and Regional history. Gray means no included group has a positive count or share. The setting follows you across dates and views in this tab. Choose **Include all** to reset it. Pie charts, single-group highlights, counts, percentages and CSV data stay unchanged. Exported map images list the excluded groups.
- **Map layers → Census table** isolates one edition and question. For example, [the 1897 census](https://peoples-of-europe.vercel.app/#table-xRU1897L) includes all 764 territorial returns. Close the table using × for the automatic map. The [source catalogue](https://peoples-of-europe.vercel.app/additional-datasets.html) covers the broader research collection. Links open editions included in the interactive map.
- **Tiles → Join tiles** combines edge neighbours with a majority above 50% after exclusions in **Groups**. Gray represents No Majority. Only this option fills gaps. A covering historic area supplies its majority from the latest eligible census before the selected window. The tooltip identifies the area and year. If that census has no clear majority or the area does not cover the gap, all but at most one neighbour on the same side of the modern international border must share a unique majority. A frontier can close an edge. At a meeting of separate datasets, the same vote applies to a strip bounded by survey edges and the frontier, even if it has no tile ID. The atlas subtracts occupied land and known blank cells before testing the strip. Neither the border nor the opposite side counts as a vote or an exception. Each inferred tile gets a full vote in the next round, until no more qualify. Coastlines, other open edges and unresolved ties stay blank. Inferred colors never add residents or observations. Turning off joining restores ordinary Tiles.
- **Pie charts** scale circle area by recorded population. Four times the population gives twice the radius. Open **Legend** for examples at the current zoom, or use **Map layers → Circle scale** to shrink all circles together. The ring around a selected place is a separate locator. Disk sizes and sector shares move smoothly between censuses. Reduced-motion mode skips the transition. [Makó](https://peoples-of-europe.vercel.app/#mako-2001) illustrates multiple responses. Disk and bar colors divide responses while the percentages in the table use residents.
- [Serbia in 1910](https://peoples-of-europe.vercel.app/#serbia-1910-areas) has 105 returns on 82 approximate tiles. [Historic Tiles](https://peoples-of-europe.vercel.app/#serbia-1910-historic) uses 16 district comparisons, combining Belgrade city and district. Alongside 46 northern municipalities the same 62 areas can be followed through 2022. [The Sava and Danube in 1890](https://peoples-of-europe.vercel.app/#danube-1890-areas) use the dated HistoGIS frontier for Serbia. The [boundary notes](Research-notes.md#census-boundaries-added-across-the-atlas) cover all 44 supplemental tables, including the other historical grids.
- **Tiles** shows the available local census geography for the selected dates. Selecting a tile follows its reporting unit through time. Documented mergers can change the displayed boundary. A village and a wider commune with the same name have separate histories. The atlas keeps census boundaries when available. For linked settlement grids, a contemporary survey with at least 75% coverage takes priority. The fallback is the finest qualifying grid in the window, with the older survey winning ties. A continuous survey retains its footprint across later national borders. Repeated entries in a tile count once. Pie charts show these same outlines, including when several places share a polygon. If all layers fall short it uses the coarsest available one. Dotted lines mark all tile edges, including 1910. Empty areas stay blank.
- [Turnu and Battonya in 1960–1970](https://peoples-of-europe.vercel.app/#turnu-1966-areas) show how the 1966 Romanian village map meets the 1960 Hungarian county map. The national border separates the two sets of colors. Where a clipped tile left a gap, the map uses the surrounding municipalities and shared edges to extend a tile on the same side. The [border method](Research-notes.md#border-gaps) also covers the adjoining borders with Serbia.
- [Arad in 1977](https://peoples-of-europe.vercel.app/#arad-1977-areas) has one census figure for five former settlement tiles. [In 1900](https://peoples-of-europe.vercel.app/#arad-1900-areas) the five report separately. In automatic **Tiles**, the map keeps independently reported land, joins confirmed mergers and cuts all occupied land out of any further historic fill. Diagonal stripes show the historic mix on the remaining land only. Select the stripes for the historic figures. They add no local population or CSV row.
- **Historic Tiles** keeps a stable area name, identifier and membership rule. By default the atlas joins the polygons shown in **Tiles** with the same period, filters and preferred census. Each local polygon belongs to at most one historic area. A striped remainder can contribute its visible land without adding a census entry. Different grids can meet where the coverage of one survey ends and another begins. A marker identifies a separate return without an assignable polygon in **Tiles**. Select it to see the figures and history. The grid stays consistent across all dates shown together. [Oradea’s 1948 return](https://peoples-of-europe.vercel.app/#oradea-1948-historic) uses three 1910 village tiles alongside the 1941 returns in the same window. A closed gap around one reporting town can supply its outline. Areas with no data stay blank. The [district register](work/research/stable-areas.csv) lists accepted links and cases left separate. Choose **Map layers → Historic boundaries → Reference area** for [fixed outlines](work/research/historic-stability.csv) across years. For example, [Cefa, Nojorid and Girișu de Criș in 1910](https://peoples-of-europe.vercel.app/#gepiu-1910-historic) share GISta village edges. A later census link affects only the year it describes. Modern national borders are the only national limits used to cut tiles. The [tile inventory](Historic-tile-inputs.csv) lists solid polygons, striped areas and markers by territory and window. The [window comparison](Historic-window-changes.csv) records the preceding change to survey selection. The preceding [survey comparison](Historic-survey-changes.csv) lists changes in boundary source or vintage and counts markers by territory, census and window. The [earlier comparison](Historic-outline-changes.csv) records the first automatic release. Each row counts reporting areas for the default measure. “Changed footprint” includes any difference in enclosed land, however small.
- A published total for one date and question replaces its village breakdown. Verified village membership takes precedence over nearby namesakes and then land overlap. [Agăș in 1930](https://peoples-of-europe.vercel.app/#agas-1930-historic) counts 3,573 residents. Delnița and Șoimeni count with Păuleni-Ciuc. [Tulgheș in 1966](https://peoples-of-europe.vercel.app/#tulghes-1966-historic) uses Varga’s commune total of 4,659. Tiles and Pie charts retain the original local returns.
- In **Historic Tiles**, reporting tiles from one territory, census date and question can fill an area when they cover at least 20% of its full reference polygon. Below that threshold, a reporting place with the same full name and a positive overlap can represent the whole historic area. [Banská Bystrica in 1980](https://peoples-of-europe.vercel.app/#banska-bystrica-1980-historic) shows 66,412 residents at 12.2% measured coverage. The panel and downloaded notes identify this assumption. A complete published return takes priority over an overlapping breakdown. [Arad in 1900](https://peoples-of-europe.vercel.app/#arad-1900-historic) combines 69,307 people across five returns. The 1940–1950 window uses the 1948 return by default. Only land inside the reference counts. Overlaps count once. In [Belgrade in 1880](https://peoples-of-europe.vercel.app/#belgrade-1880-historic) Opovo belongs to its own historic area. The tiles for Borča and Ovča cover 5.4%. The map keeps the area blank and offers the later series from 1900. Both village returns remain in Pie charts and Tiles. The [coverage report](work/linked-returns.csv) includes the measured percentages.
- Some districts cross several historic areas. The atlas can place an individual return when later censuses agree on the municipality for the same place and the point lies inside both boundaries. The [list of affected historic tiles](Historic-settlement-links.csv) compares the first 477 areas linked in 1900 and 1910. Further [district settlements](work/research/map/district-settlements.csv) use the same containment checks on a single later municipal grid. For example, open [Slovenia in 1910](https://peoples-of-europe.vercel.app/#slovenia-1910-historic) and select Ljubljana. Its nine local returns cover 29.5% of the reference area and report 49,484 people. A partial total can omit other residents.
- Choose **Language** to the right of **Subscribe** to change the interface and place names together. The atlas remembers the selection in your browser when possible. English keeps the present local title. Other choices show the requested name when available, followed by the local name. On the map, a name in another language appears in italics. For example, Hungarian displays *Nagyvárad* in Romania and upright Debrecen in Hungary. Local names and fallbacks stay upright. The remaining names follow the latest nationality shares in descending order. Where nationality data are absent, the latest language shares determine the order. [Cluj-Napoca](https://peoples-of-europe.vercel.app/#transylvania-1910-historic) shows Kolozsvár before Klausenburg even in 1910. Open [Oradea](https://peoples-of-europe.vercel.app/#oradea-1977-historic) and try Hungarian. In [Frauenkirchen](https://peoples-of-europe.vercel.app/#frauenkirchen-1910-historic), click the one-line preview under the title to read one name per language. Click it again to collapse the list. **Recorded spellings** below the chart includes additional historical forms. The search accepts these spellings too.
- [Recaș in 1930](https://peoples-of-europe.vercel.app/#recas-1930-areas) illustrates how the chart lines up related Slavic categories. Compare Other in 1900 and 1920, Šokac in 1910 and Serbian in 1930. The colors, labels and counts remain those of each census.
- In [Carașova](https://peoples-of-europe.vercel.app/#carasova-2011-historic), compare 1977 and 1992. A large rise in Other can align with a similarly sized fall in a named group. The gray band moves to keep other groups aligned. Its label, counts and meaning stay unchanged.
- [Șinteu in 1850](https://peoples-of-europe.vercel.app/#sinteu-1850-areas) opens on Valea Târnei. All seven places recorded in the Bihor table match the village grid. In [1900](https://peoples-of-europe.vercel.app/#sinteu-1900-historic) three villages have 1,822 people in all. Their tiles cover 39% of the reference area, so they qualify for a striped history bar. The complete series starts in 1930. Narrow gaps in the source linework have been repaired along shared edges.
- [Șinteu in 1977](https://peoples-of-europe.vercel.app/#sinteu-1977-historic) combines four published village returns with 1,868 residents, including the 776 in Șinteu village.
- [Oradea in 1977](https://peoples-of-europe.vercel.app/#oradea-1977-historic) shows one city return for the unified municipality. The [Girișu de Criș historic area](https://peoples-of-europe.vercel.app/#giris-1977-historic) groups two 2021 municipalities. Compare the individual village tiles in [1910](https://peoples-of-europe.vercel.app/#giris-1910-areas) and [1977](https://peoples-of-europe.vercel.app/#giris-1977-areas) to see how both editions meet the same border.
- [Valea Ierii in 1920](https://peoples-of-europe.vercel.app/#valea-ierii-1920-historic) has no separate published total. The 2,196 residents of Hășdate and Finișel count once in Săvădisla’s 7,055. Valea Ierii first reports separately in 1930. The [coverage review](work/linked-returns.csv) lists exclusions for insufficient land coverage or a cross-border match.
- Compare [Borod in Tiles](https://peoples-of-europe.vercel.app/#borod-1900-areas) with [Borod in Historic Tiles](https://peoples-of-europe.vercel.app/#borod-1900-historic). In 1900 the village has 2,558 residents. The five contributing villages together have 4,715. The [1956 return](https://peoples-of-europe.vercel.app/#borod-1956-historic) supplies one commune total.
- [Gepiu village in 1910](https://peoples-of-europe.vercel.app/#gepiu-1910-areas) has 1,621 residents. The [2021 Gepiu commune](https://peoples-of-europe.vercel.app/#gepiu-2021-areas) has 2,216 and covers a different territory. [The larger Cefa comparison](https://peoples-of-europe.vercel.app/#gepiu-1910-historic) follows the eight villages in the wider 1956 commune.
- Select [Szentes in 1910](https://peoples-of-europe.vercel.app/#szentes-1910-historic) or [in 2011](https://peoples-of-europe.vercel.app/#szentes-2011-historic). Both dates refer to a combined area. Select a component in **Tiles** to see its separate history.
- Select [Ohaba Lungă](https://peoples-of-europe.vercel.app/#ohaba-lunga-1910-historic) or [Dumbrava](https://peoples-of-europe.vercel.app/#dumbrava-1920-historic). In 1910 the former covers four villages with 3,167 people and the latter covers three with 4,413. The [method and limitations](Research-notes.md#comparing-a-fixed-area-through-time) explain the crosswalk.
- [Romania](https://peoples-of-europe.vercel.app/#romania-2021-areas) and [Poland](https://peoples-of-europe.vercel.app/#poland-2021-areas) have 3,181 and 2,477 local outlines respectively for both 2021 census questions. Coverage is partial in other years and regions. Some official units include multiple villages.
- [Gurani in 2011](https://peoples-of-europe.vercel.app/#gurani-2011-areas) has 618 residents. In [Historic Tiles](https://peoples-of-europe.vercel.app/#gurani-2011-historic) it contributes to Pietroasa, with 3,209 residents across seven villages.
- Try [the Apuseni in 1966](https://peoples-of-europe.vercel.app/#apuseni-1966-areas). Vadu Moților combines 15 entries including Dealu Frumos and După Pleșe. Expand **View sources** to see all 3,049 people by settlement. Select a village to switch to its individual record or use its book icon to see the source. **Export** offers the history, contributing records and visible area totals separately.
- [Sântandrei in 1966](https://peoples-of-europe.vercel.app/#santandrei-1966-historic) combines the Sântandrei and Palota tiles. Select 1956 to see the same historic area with a single commune return. In [1930](https://peoples-of-europe.vercel.app/#palota-1930-historic) the two village returns total 4,882. [Tămășeu in 2002](https://peoples-of-europe.vercel.app/#tamaseu-2002-historic) contributes to the wider Biharia area with 5,870 residents across six villages.
- [Nușfalău in 1920](https://peoples-of-europe.vercel.app/#nusfalau-1920-historic) combines four villages with 4,870 residents. The source notes explain [the one-person discrepancy](Research-notes.md#nușfalău-and-bilghez).
- Try [Transylvania in 1910](https://peoples-of-europe.vercel.app/#transylvania-1910-areas) and [Transylvania in 1920](https://peoples-of-europe.vercel.app/#transylvania-1920-areas). With **Map layers → Area boundaries → Historical reference**, of 3,948 mapped 1920 returns, 3,943 have a direct 1910 match. All 3,948 enter a geographic total by location. See [the locality comparison](work/Transylvania-1910-1920.csv) for the source pages. For 1992, **View mother tongue** appears beside **Show all groups** in Cluj. The chart stays in place when that option disappears. The CSV includes `outline_year`, `outline_source` and `outline_reused`.
- Solid green-gray borders show the modern map. Oak dashes show historical differences on 31 December of the date in the map key. In a window this is the focused census or the latest census year on file in that interval. Historical lines are an optional overlay. From 2020 onward only modern lines are available. Choose **Map layers → National borders** for modern only or to hide both.
- To inspect the modern border along the Ipoly, search for **Balassagyarmat** and zoom in. Historical and modern national borders use the same zoom-dependent detail. At close zoom the atlas draws every distinct source vertex on the visible line. The historical surveys can be less precise. Zoom in between [Sântandrei and Oradea](https://peoples-of-europe.vercel.app/#santandrei-1910-historic) to inspect the shared 1910 survey line.
- **Regional history** maps 134 census observations on 13 territories from 1880 to 2002. Select [Present territories](https://peoples-of-europe.vercel.app/#regions-1910) or [Historical territories](https://peoples-of-europe.vercel.app/#regions-1910-historical). Each layout has shared borders and one outline per region. Click a blank outline to see its available dates. **Regional tables** keeps the full 14 series, including early estimates and enumerations. Each table links back to its mapped censuses.
- **Export** offers a high-resolution map PNG, a dedicated Transylvania print map, a place or area history, and a CSV of census records inside the viewport. The latter includes small places hidden by decluttering.
- **Sources → Coverage** lists places and measures by year. Selecting a year in the table fits its coverage. Open a place’s notes to follow the source back to its row or page. Read [Research notes](Research-notes.md) before comparing different sources.

## Open a featured view

Use the following fragments with the HTML file. The same addresses work on a static host.

- `index.html#regions-1910`
- `index.html#regions-1910-historical`
- `index.html#borod-1941-historic`
- `index.html#dobresti-1941-historic`
- `index.html#england-2021-areas`
- `index.html#ireland-2011-historic`
- `index.html#albania-2011-areas`
- `index.html#albania-2023-historic`
- `index.html#himare-2011`
- `index.html#osijek-1900-historic`
- `index.html#levice-1900-historic`
- `index.html#esztergom-1920-historic`
- `index.html#campulung-1992-historic`
- `index.html#senj-1921-historic`
- `index.html#bulgaria-2011-historic`
- `index.html#bulgaria-2021-historic`
- `index.html#borod-1900-areas`
- `index.html#borod-1900-historic`
- `index.html#gepiu-1910-areas`
- `index.html#gepiu-1910-historic`
- `index.html#gepiu-2021-areas`
- `index.html#borod-1956-historic`
- `index.html#ohaba-lunga-1910-areas`
- `index.html#szentes-1910-areas`
- `index.html#szentes-2011-areas`
- `index.html#salonta-1910-areas`
- `index.html#debrecen-1910-areas`
- `index.html#dumbrava-1920-areas`
- `index.html#nusfalau-1920-areas`
- `index.html#santandrei-1910-areas`
- `index.html#tamaseu-2002-areas`
- `index.html#mako-2001`
- `index.html#gurani-2011-areas`
- `index.html#apuseni-1966-areas`
- `index.html#basin-1910-areas`
- `index.html#hungary-1900-areas`
- `index.html#hungary-1920-areas`
- `index.html#hungary-1930-areas`
- `index.html#hungary-1941-areas`
- `index.html#hungary-1960-areas`
- `index.html#galicia-1900-areas`
- `index.html#bohemia-1910-areas`
- `index.html#transylvania-1910-areas`
- `index.html#transylvania-1920-areas`
- `index.html#transylvania-1992-areas`
- `index.html#switzerland-1880-areas`
- `index.html#switzerland-2000-areas`
- `index.html#transylvania-1992`
- `index.html#empire-1910`
- `index.html#budapest-1949`
- `index.html#slovakia-1930`
- `index.html#vojvodina-1921`
- `index.html#balkans-1990`
- `index.html#yugoslavia-1961`
- `index.html#balkans-2010`
- `index.html#balkans-2020`
- `index.html#galicia-1900`
- `index.html#bohemia-1910`
- `index.html#adriatic-1910`
- `index.html#greece-1928`
- `index.html#poland-1921`
- `index.html#poland-2021`
- `index.html#romania-2021-areas`
- `index.html#ukraine-2001`
- `index.html#tyrol-2024`
- `index.html#austria-2001`
- `index.html#carinthia-2001`
- `index.html#baltic-2021`
- `index.html#latvia-1935`
- `index.html#moldova-2024-areas`

For a private local web server, run `python3 -m http.server 8090 --bind 127.0.0.1` from the directory containing index.html. The single HTML file is the only file a static host needs. Review source terms before publishing or distributing the data.

## Hosted version

Run the following from the repository root to verify the processed data and build the hosted version. The guide, update log and subscription form can open before any map data are requested. Select **Load map** to start the download. **Open map** appears after the first drawing is ready. A shortcut or a direct map link opens the requested view. The downloadable single file contains the same records, cartography and controls.

```sh
(cd work && python3 audit.py && python3 build.py --web ../public)
python3 -m http.server 8090 --bind 127.0.0.1 --directory public
```

The local HTTP server serves the map in `public/`. The hosted release also uses `api/digest.mjs` and the `/updates.xml` rewrite in `vercel.json`. The web build generates the function beside `public/`.

The main web map groups data by subject, survey, time span and geographic area. Each compressed part has its own SHA-256 filename. Keep the immutable cache header on `/assets/` and let the browser revalidate the main HTML. Regional history opens without local census files. Tiles and Pie charts request distributions by date and fetch polygons as needed for drawing and coverage. Historic Tiles also loads the earlier distributions used to compare contributors. Only the chosen translation downloads. The web build uses Node.js for Brotli compression and the [brotli-dec-wasm 2.3.2 decoder](https://www.npmjs.com/package/brotli-dec-wasm/v/2.3.2) under its [MIT license](work/vendor/brotli/LICENSE-MIT.txt). The decoder stays on the application origin if a data mirror is configured.

To rebuild the geographic selection from the raw sources, run **python3 compile_extent.py /path/to/raw** from **work/** with the research environment. The inputs are [HistoGIS 9950](https://histogis.acdh.oeaw.ac.at/shapes/shape/detail/9950) in **histogis.zip**, [Natural Earth 1:10m countries](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/) in **earth/** and the existing atlas cartography. The generated selection and background layers in **work/extent/** keep geospatial dependencies out of the web build. Refresh the browser audit after a change. It checks both the complete archive and the public edition, with separate reports in **work/research/** and **work/research/extent/**.

The generated `extent/modern.bin` holds the focus tint (0), national borders (1–3), geographic shoreline (4) and Caspian water with its islands (5). These background paths do not clip census fills, markers, search or hit tests. Run `python3 test_map_edge.py ../index.html` or pass the local website URL to verify the background, motion preview and exported map. The test uses Playwright and Pillow.

Run broad browser checks against the local web build. From `work/`, run `python3 test_data.py` to check Data, Contact, the coverage grids and their published inventories. Run `python3 test_delivery.py` for transfer, repeat visits and backup hosting. After building both editions, `python3 test_web_assets.py` checks the decoded web map against the standalone data. It requires Node.js. For live checks, `atlas_browser.atlas_page` starts a fresh Chromium profile and shares only the public site's HTTP cache between tests. Close the page context when finished. Run `python3 test_delivery.py https://peoples-of-europe.vercel.app/` to check a delivery change on production.

### Checking imports before release

When changing an import, its geography, or the rules for choosing a census, run `python3 -m research.map_audit --refresh` from `work/` with Playwright and Chromium installed. This builds a temporary standalone atlas and measures the actual map in the browser. The audit checks both automatic tile views across census questions, dates, windows and isolated tables. It opens Tiles first, checks the source, date and polygon vertices of each historic input against that view and rejects reused polygons. It checks all years of each window together and detects repeated parcels and competing survey vintages. It stops the release if two grids appear inside one dataset for a census year. A published cross-border return still counts once. Review the changes in [mapped units](work/research/map-coverage.csv), [source contributions](work/research/import-audit.csv) and [separate tables](work/research/table-coverage.csv). The public build checks the input and report digests in `work/research/map-audit.json`. Include the refreshed reports and digest in the same commit.

Compare the [selection audit](work/research/extent/dataset-audit.csv) against the original roster. Every source-year is selected in full or excluded in full. Selection checks boundaries, locations, documented reporting territories and editions split across files. The audit includes the local and commune records, both comparison maps and all three regional layers. It hashes the identities and reported figures before selection. Run `python3 test_whole_datasets.py` to check those rules.

The [source archive](work/research/source-rows.zip) keeps the complete tabulations for supplementary series with missing, ambiguous or competing rows. Read the [index](work/research/source-rows.csv) before using the CSVs. Source lines can be headers, subtotals or overlapping units. When one line contains two rows, the second has the suffix #2. The line address 17#2 in Nowogródzkie identifies Lachowicze. They do not all count towards mapped population. Rebuild with `python3 -B -m research.rosters /path/to/atlas-inputs` and check with `python3 -B -m research.rosters`. The website offers the separate download under **Data → Sources**.

Check any difference from `census-coverage.csv` against the source before updating that catalogue. Investigate missing observations, duplicates, failed control totals and dropped locations. A regional link can represent a survey, a single town or a national return. Only describe a local map as complete after checking the relevant reporting units, date, geography, question and population against the source. [Examples and limitations](Research-notes.md#what-appears-on-the-map) explain the counts.

After building, `python3 -m research.map_audit --check http://127.0.0.1:8090/` compares a running atlas with the three reports. Use `python3 test_soviet.py http://127.0.0.1:8090/` to compare source rows, counts and clickable areas across the Soviet reporting grids. Use `python3 test_map_coverage.py http://127.0.0.1:8090/` to check the displayed grids and follow links on desktop and mobile. Substitute the current server URL for these checks.

### Optional static data host

The default build serves every file from the existing site. To use a separate Cloudflare Pages project for the main map data, build the same Git commit with `cd work && python3 build.py --web ../public && python3 publish_assets.py ../public ../mirror` and publish only `mirror/`. Start with an empty output directory. The script checks the hashes and copies only files referenced by the current map. Its `_headers` permits public, credential-free reads and browser caching.

Verify the uploaded byte hashes and cross-origin headers before setting the main web build's `ATLAS_ASSET_ORIGIN` to the HTTPS origin of that project. Keep the assets in the main deployment as well. If a mirrored file is missing, damaged or late, the browser requests that file from the main site. Unset the variable and rebuild to use only the main site again. The domain, map links, downloads and subscription feed continue to use their existing URLs.

The [peoplesofeurope project](https://vercel.com/ezsurkas-projects/peoplesofeurope/settings/git) should build and publish pushes to `ezsurka/peoplesofeurope` on `main` automatically. Follow the [release checks](AGENTS.md) to verify the Git connection, production commit and live map. To check the 20% land rule and the namesake exception on the deployed map, run `python3 work/test_territory.py https://peoples-of-europe.vercel.app/` and `python3 work/test_gaps.py https://peoples-of-europe.vercel.app/` with the browser test dependencies installed.

## Publishing an atlas update

The update log and daily Atom digest come from `work/site/updates.json`. The page shows each change as soon as the release is live. Each active calendar day in Europe/Budapest produces one feed entry containing all that day’s changes. The endpoint publishes it at the next local midnight, including after a daylight saving change, without another deployment. Days without entries are skipped. [Feedrabbit](https://feedrabbit.com/) polls this feed, delivers email and manages opt-ins and unsubscribes. Existing subscriptions keep their URL. Actual delivery time depends on Feedrabbit. The atlas stores no subscriber addresses.

The public Atom feed and each daily digest include the atlas author’s email address. Each digest also includes a direct email link because Feedrabbit controls the message headers, including `Reply-To`. Set the contact address in `work/updates.py` and regenerate `api/digest.mjs` with the web build.

The run time next to **Get updates by email** expands to daily totals. The local release command refreshes `work/site/runtime.json` from recorded Astra 6.3 Max task durations in the atlas workspaces. Independent tasks add separately, including tool use and interrupted work. An unfinished task counts only to its last recorded activity. Totals exclude other models, automatic reviews and gaps between tasks. The records do not separate inference time from tool use.

On each development day using Astra 6.3 Max, run `python3 -B atlas_runtime.py` from `work/` before building. Use `--project-root` to point an isolated checkout to the original workspace. Publish only the aggregate snapshot. Web, chapter and offline builds read the same snapshot. They do not need the editor’s local session history.

To announce a user-visible change, run the following command from `work/` after editing the atlas. Replace the example title, note and optional map with the actual change.

```sh
python3 updates.py "Title of the change" "What readers can now explore." --map transylvania-1920-areas
python3 build.py --web ../public
python3 build.py ../index.html
python3 build.py --chapters ..
python3 test_updates.py ../index.html
```

Commit the update log and generated `api/digest.mjs` together. Keep the UTC timestamp of an existing log entry when fixing its text. Individual links continue to use `?update=` with the timestamp in milliseconds. Each daily link uses `?digest=YYYY-MM-DD`. Pre-digest items retain their original IDs to avoid repeat alerts. The digest tests use Node.js 18 or later to simulate publication across midnight without sending email or subscribing a reader.

## Rebuild the offline website

From this directory, the following commands use only the processed data, embedded fonts and Python standard library. The source package was prepared with Python 3.12.3 on little-endian Linux.

```sh
cd work
python3 audit.py
python3 build.py ../index.html
python3 build.py --chapters ..
```

Keep the two regional HTML files and CSVs beside the main file. The distributed offline main file is named `Peoples-of-Europe.html`. Use that name when rebuilding locally so the **All Europe** link can find it. Web builds emit the maps and their smaller bundles automatically. Run `python3 test_chapters.py ..` after installing the browser test dependencies. From the directory holding the input snapshots, `python3 case_studies.py` reproduces the tables and `built/chapters.json`. The two editions use the files under `v24/raw` and the archived 2011 and 2021 GISCO inputs. Source URLs and SHA-256 digests are in `sources.tsv` and `inputs-sha256.tsv`.

The build joins the HTML, CSS and JavaScript in `site/` to a gzip bundle of the data in `built/` and font files in `fonts/`. The standalone HTML uses no external script imports. To preview changes without overwriting the packaged site, pass another output filename.

The census views draw up to a quarter of the viewport beyond each edge for short drags, wheel zoom, pinch and zoom buttons. A wider preview fills the surroundings during longer gestures. The map and labels move together over a fixed input surface. After release the map restores full detail, positions labels and updates selection targets, the legend and the local timeline. Large and high-density displays use a capped preview during motion. Exports always draw the vector paths at output resolution.

The atlas keeps up to four recent census layouts, three native map images and twelve sets of visible dates in memory. A layout depends on the census table, date window, measure and boundary settings. Reusing an image also requires the same viewport, selection and visual settings. Labels are redrawn in the current language. Pointer movement over a dense map checks nearby candidates in paint order before testing their exact shapes. Dragging the timeline previews dates and applies the chosen date after an 80 ms pause or on release. Keyboard navigation updates the map immediately.

The browser icon uses the header compass with a cream circular backing. After editing that compass, run `python3 icons.py` from `work/` with Playwright and Chromium installed, then rebuild the site.

### Tests

For the country index, serve the web build of `public/` locally and run `python3 research/countries/test_map.py http://127.0.0.1:8000/` from `work`. The test opens each published question, checks all eight periods and verifies that the country and local layers stay separate.

The Playwright tests use a locally installed Chromium build. The offline checks disable network access. After building the hosted version, run `python3 test_guide.py` from `work/` to check the opening guide against `public/` on a temporary local server.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 test_atlas.py ../index.html
python3 test_styles.py ../index.html
python3 test_historic_detail.py ../index.html
python3 test_windows.py ../index.html
python3 test_dates.py ../index.html
python3 test_areas.py ../index.html
python3 test_pan.py ../index.html
python3 test_rendering.py ../index.html
python3 test_motion.py ../index.html
python3 test_spatial.py ../index.html
python3 test_gurani.py ../index.html
python3 test_local_time.py ../index.html
python3 test_official.py ../index.html
python3 test_hungary.py ../index.html
python3 test_interwar.py ../index.html
python3 test_counties.py ../index.html
python3 test_nusfalau.py ../index.html
python3 test_bihor.py ../index.html
python3 test_comparisons.py ../index.html
python3 test_szentes.py ../index.html
python3 test_time_motion.py ../index.html
python3 test_matching.py
python3 test_icons.py
python3 test_tiles.py ../index.html
python3 test_frontiers.py ../index.html
python3 test_border_fills.py ../index.html
python3 test_fixed.py ../index.html
python3 test_settlement_links.py ../index.html
python3 test_refinements.py ../index.html
python3 test_alignment.py ../index.html
python3 test_outline_inventory.py ../index.html
python3 test_stable_windows.py ../index.html
python3 test_automatic_outlines.py ../index.html
python3 test_surface.py
python3 test_names.py ../index.html
python3 test_regions.py ../index.html
python3 test_territory.py ../index.html
python3 test_gaps.py ../index.html
python3 test_austria.py ../index.html
python3 test_western.py ../index.html
python3 test_europe.py ../index.html
python3 test_croatia.py ../index.html
python3 test_returns.py ../index.html
python3 test_albania.py ../index.html
python3 view_audit.py ../index.html reports
python3 test_updates.py ../index.html
```

The desktop and touch checks cover historical-name searches, chart controls, source dialogs, census measures, panning, wheel and keyboard input, playback, PNG downloads and CSV contents. The local timeline check walks through the Gurani area, changes measures, checks polygon holes and visits an empty ocean view. The Europe timeline check steps through 31 five-year windows, 16 decades, 80 source dates and 135 model years. The audit checks row uniqueness, counts, source keys, same-year denominators, example localities, regional sums and grid decoding. These checks do not certify every geocode or the original enumerators’ methods.

### Optional raw-data refresh

For Austria, run `python3 -m research.austria /path/to/Umgangssprache.ods` from `work/` to recheck [Statistics Austria table A1](https://www.statistik.at/fileadmin/pages/402/Umgangssprache.ods) and refresh the 27 state rows. The country extractor reads column B independently. Run `python3 -m research.geometry.austria /path/to/atlas-inputs` with the GISCO 2010 and LSIB downloads to regenerate the disjoint state grid. The normal build uses the checked-in table and polygons and publishes `austria-states.csv`.

The 428 source snapshots total about 5.93 GB. The package includes the processed layers. Work in a fresh copy since a refresh rewrites intermediate tables and output files. Unpacking the global World Polygons data uses about 6 GB of extra space at its peak.

1. Install Poppler’s `pdftotext` and MDB Tools’ `mdb-export`. Create a Python environment, then install `requirements.txt` from the work folder. The pinned versions record the build environment.
2. Read `sources.tsv` and `inputs-sha256.tsv`. Place the downloaded files at those relative paths, or run `python3 prepare.py --download` for sequential public downloads. For a cached run, use `python3 prepare.py`.
3. Changed files stop the build by default. Some sites regularly update their data or their HTML. Compare the table layout and definitions before using `--allow-changed`. The hegdata commit is `1a692c71a86f679f7985705cf61f77bd1c482b4e`. A GitHub archive for a pinned commit can differ in directory name and checksum from a branch archive.
4. Check the row counts and warnings. Review `skipped.tsv` and the new table definitions if a source changes, then repeat the browser tests.

The scripts are specific to the source editions. The import order is `census.py`, `add_tk.py`, `regions.py`, `budapest.py`, `expand.py`, `augment.py`, `swiss.py`, `modern.py`, `geo.py`, `link_places.py`, `local_areas.py`, `boundary_detail.py`, `south_tyrol.py`, `spatial.py`, `romania_2021.py`, `official_areas.py`, `hungary_1900.py`, `hungary_interwar.py`, `compare_areas.py`, `hungary_counties.py`, `hungary_1941.py`, `romania_splits.py`, `romania_history.py`, `partition.py`, `oradea.py`, `regional.py`, `new_tables.py`, `tile_frontiers.py`, `case_studies.py`, `fixed_areas.py`, `heg.py`, `western.py`, `collect_refinements.py`, `place_names.py`, `audit.py` and `build.py`. The Budapest import uses `buds.py` for table 5 extraction and reconciles each set of suburban counts with table 5/a. The crosswalk in `crosswalk.tsv` is checked against the Varga and GISta inputs. The second pass in `link_places.py` verifies the reviewed links in `place-links.tsv` within 10 km and generates `Transylvania-1910-1920.csv`. Run it once on freshly imported data. The documented observation counts are for this snapshot.

### Data layout

- `romania_history.py` reconciles 70 village assignments where an administrative link and an independently matching 1910 return agree. It also recovers 14 missing 2002 observations. `villageRefs.json` stores the source page, the initial overlap assignment and the corrected owner. The 2002 rows retain the original commune and source line.
- `oradea.py` checks the unnumbered tables for Episcopia Bihorului and Seleuș against the 1910 rolls and the aggregate population and category counts in Varga. It adds 12 records and two links to the comparison CSV.
- `tile_frontiers.py` builds `frontiers.json` from the modern land boundaries and corresponding country polygons in `earth/modern.gpkg`. It uses projected coordinates at the same precision as the modern basemap. Where both sides have reported settlements, `detached_parts` checks location and administrative ownership to keep the opposite side separate in Tiles. The atlas retains these variants for the fixed comparison and for borrowed outlines at contacts between independent surveys. The browser decodes the changed polygons on demand. The boundary display switch controls the line layer only.
- `python3 -m research.map_audit --refresh` runs `survey_seams.py` before measuring coverage. This requires Shapely 2.1 or later. It rebuilds the shared edges of the original grids, rejects lost cells and inconsistent boundaries, and indexes actual contacts between potential neighbors. The browser checks the reporting year, dataset and survey of the active neighbors for each window. The audit fails if a local reporting unit uses a different year’s survey when it has a matching edition. Run `python3 test_join_tiles.py`, `python3 test_interwar.py` and `python3 test_border_fills.py` to check inferred fills, dated survey selection and mixed borders.
- `partition.py` consolidates the area assignments after the village checks. It builds `partition.json` and `comparisons.json` from the intermediate table. `test_partitions.py` checks overlap within this crosswalk.
- `regional.py` imports the additional geoBoundaries inventories. `new_tables.py` uses `statfin.py`, `greek_regions.py`, `balkan_tables.py`, `city_returns.py`, `croatia.py` and `settlement_repairs.py` to link the dates, municipal returns and verified city components. `collections_atlas.py` combines them with the original observations before publication and losslessly delta-encodes the local geometry. The audit checks both the original import and the resulting combined dataset.
- `site/territory.js` projects the reporting tiles and reference boundary to equal-area coordinates. A scan across their edges measures the union inside the reference, with each patch of land counted once. The result is cached by geometry. The minimum applies to the map, timeline, chart and CSV.
- `build.py` checks the versioned geography and census dates in `research/map/stable.json.gz`. With unchanged inputs a normal build needs only the Python standard library. For a geography or census inventory update use NumPy and Shapely 2.1 or later. The same build refreshes changed areas and their neighbors and writes proposals to `research/stable-areas.csv`. Review the seat, covered territory and predecessor list before marking a candidate `join`. Commit both files with the input data. Confirm cache invalidation with `python3 test_stable_inventory.py` and check the browser with `python3 test_stable.py ../index.html`.
- Regenerate the Romanian heading extract with `python3 research/commune_returns.py PATH_TO_CENSUS_DOWNLOADS` using the county text files in `pdf/` and `ro2011.html`. The coverage CSV distinguishes these historic-only observations using the suffix `-commune`.
- `view_audit.py` walks the default census views in a browser. It checks area and contributor identity, generates the coverage reports and marks large population changes for source review. Copy `coverage-sources.csv` to `census-coverage.csv` and both `coverage-flags.csv` and `linked-returns.csv` to the work folder after a data refresh.
- `local_returns.py` and `tk_rows.py` link the additional Romanian and Slovak entries during the `new_tables.py` import. The documented municipal seats also inform `tile_frontiers.py`. `croatia_1900.py` verifies seven language columns and the population against county and city totals. `bulgaria.py` checks both national series and reconciles the 2011 settlements with their municipalities. The gazetteer attribution is in [the bundled license](work/bg-gazetteer-LICENSE.txt).
- `albania.py` verifies the local and county returns against INSTAT geography, matches the two editions by largest land intersection and checks county membership. The 2023 polygons are grouped into counties. Source boundaries © INSTAT via ASIG and [My Geocode](https://www.mygeocode.com/download/albania/statistics/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [the methods](Research-notes.md#albania-in-2011-and-2023).
- `fixed_areas.py` builds `fixed.json` from the geographic inventories and crosswalks. The 34,398 reference units include 261 previously unlinked Macedonian settlements, 34 Slovak boroughs and 242 other added reference cells. `western.py` adds 10,537 comparison groups, including boundary editions for each census in England, Wales and Ireland. See [sources, category definitions and geography](Research-notes.md#england-wales-and-ireland).
- `tile-inventory.json` records the automatic local tile IDs by territory and date. To refresh after a change to the census or tile planner, build a preliminary offline map, run `python3 capture_tiles.py ../index.html` with Playwright, then `python3 collect_refinements.py`, `python3 border_fills.py`, `python3 audit.py` and rebuild. The capture reads the local map only. The dated British and Irish editions have their own official inventories.
- `border_fills.py` reads the finished local grids, reference areas and `earth/modern.gpkg` to build `built/borderFills.json`. It stores only changed drawings. When a historic outline combines several cells, the script dissolves their repaired edges for that census. Single-cell editions reuse the local drawing. The land test uses the original survey polygons.
- `fit_editions.py` reports survey resolution in [boundary-fit.csv](work/boundary-fit.csv). `boundary-calendar.json` gives the number of reporting areas for window selection. `swiss-vintages.json` records each Swiss inventory. `refine_areas.py` matches nearby namesakes on the complete grids and uses equal-area intersection for the remaining cells. `pack_refinements.py` combines the clipped cells for each census, gives both views the same repaired edges and dissolves each union. Each local cell can appear only once per date. `test_fixed.py` checks all 44,935 reference shapes and the national perimeters where the raw basemap is installed. `test_alignment.py` tests shared selection, Salonta and the charts for Carașova and Recaș.
- `place_names.py` uses the census gazetteers, GISta, the Varga crosswalk and [GeoNames alternate names](https://download.geonames.org/export/dump/readme.txt) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The input manifest includes country files and their language tables. `site/names.js` orders the labels at display time. Names have no role in the population calculations.
- `compare_areas.py` builds the initial `comparisons.json` from the census-linked map polygons in an equal-area projection. The keys are reference units. The values give each source tile and its percentage inside the outline. `site/tiling.js` chooses the regional layer once per census and question. `site/comparisons.js` builds exact histories and combines returns by year and question for the historic map, chart and exports. `site/time-motion.js` interpolates disk areas and sector shares in a separate canvas, leaving selection, totals and exports on the target census.

- `census.json` contains arrays of display name, other name, geographic context, longitude, latitude, observations, atlas identifier and optional GeoNames identifier. The other name can also identify the municipality that absorbed a place.
- An observation is year, measure, source key, population, alternating group codes and counts, and optionally the PDF page, scan image, TK row or HTML line and a short label. Measure codes are N for nationality or ethnicity, L for mother tongue or reported language, U for daily language and X for overlapping affiliations. Labels and source keys resolve in `site/atlas.js`, `poplinks.json`, `tklinks.json`, `extraLabels.json` and `ext.json`.
- For `shares` (South Tyrol) and `rounded` (Latvia 1989), the values in the group array are hundredths of a percentage point. They can differ slightly from 10,000 in total because of published rounding. The area of the disk uses resident population. The atlas does not impute category headcounts. CSV exports leave those count cells empty. For `manylang`, multiple responses to the language question are allowed. The single-color symbol identifies the leading group.
- `additional-tables.csv` contains the newest import by table, year and measure, including selected skip counts. `tableTitles.json` names these tables. The last fields in their `ext.json` entries contain an explanatory note and optionally an additional population source. The build uses the same records for every window size.
- `ext.json` maps the additional source keys to collection, geographic area, reporting unit, source URL and table family. `detailDistricts.json` identifies districts hidden by the 1910 local layer. `crosscheck.json` contains expansion import counters and selected skip reasons. These counters do not include every filtered raw row. `expanded-tables.csv` summarizes retained observations with source URLs and date by unit.
- Swiss observations also carry the index of the historical municipal outline and its official center in `swiss.json`. The renderer uses the census date to select both.
- `hungary_1900.py` validates the bundled `hungary-1900.csv` against `MO_NEP_1900` in `hu.accdb` when refreshing raw data. The scan is linked for review and is unnecessary for rebuilding. The `h00` record stores a PDF page, local names and any register discrepancy, then the printed page number. The standalone audit checks every language row and eight printed county totals.
- `hungary_interwar.py` reads [the verified transcription](work/hungary-interwar.csv) of 5,964 returns. After the five core observation fields, `h20` and `h30` store PDF page, 1910 settlement name, printed page and table number. The audit checks the counts, printed subtotals where supplied, unique year and settlement keys, source pages and reference geometries. The archival PDFs are optional for review.
- `hungary_counties.py` checks 21 KSH tables, joins 19 county polygons from [Eurostat GISCO NUTS 3, 2010](https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_01M_2010_3035_LEVL_3.geojson) and uses the existing 2021 capital outline. © EuroGeographics for the administrative boundaries. It adds national tables to Regional history.
- `hungary_1941.py` validates the [city transcription](work/hungary-cities-1941.csv) against 24 group totals. It keeps existing records with matching population and adds only the missing city and question combinations. Each `h41` record stores the source PDF page, period name and printed pages.
- `link_places.py` restores 27 numbered 1920 returns where Varga explicitly gives a different sum in a village footnote. Field 7 stores the confirmed sum. The printed population remains in field 3. `romania_splits.py` checks the 1956 village lists and generates `communes.json`. `site/communes.js` builds histories on these wider outlines. See [the checks](Research-notes.md#romanian-commune-splits).
- `collections_atlas.reconcile_villages` checks five village series against the 2002 and 2011 village populations before applying the commune headings. `site/linked.js` indexes the historic area that contains each local tile in each census. `test_linked.py` checks the 1920 map, the area chart, full-window date selection, the reference layer, the local returns and their exports. `view_audit.py` writes `linked-returns.csv` alongside the coverage tables.
- `romania_2021.py` completes the two 2021 census questions and generates `roCodes.json`. `official_areas.py` matches official units by census source and place, using the Romanian commune crosswalk, Polish TERYT codes, Austrian GKZ identifiers, documented Romanian village membership, names and coordinates. `official.json` contains the dated units and the reason for each assignment. The sites and their original records remain individually accessible. See [the methods and coverage table](Research-notes.md#official-local-boundaries).
- `localAreas.json` holds Galician, Czech, Austrian judicial and South Tyrolean municipal polygons, plus Hungarian counties. `local_areas.py` adds the 75 rows documented in `galicia-supplement.csv` after the earlier `expanded-tables.csv` stage. Run the supplement only on the fresh import.
- `south_tyrol.py` checks the 1971 and 1981 ASTAT declaration counts from `south-tyrol-1971-1981.csv` against district totals and joins separate resident totals and GISCO polygons by ISTAT code.
- After building the dated outlines and border fills, run `python3 survey_lines.py` to rebuild `surveyLines.json`. Matching endpoints identify shared 1910 edges, with interior vertices stored once as coordinate differences. The drawing and hit tests use these bends in either direction. Census coverage uses the original survey rings.
- `boundary_detail.py` restores detailed boundary segments where display simplification changes point membership. It checks all placements against the original settlement shapefile. `spatial.py` applies ID, full-name and spatial matching in order and stores the reason and distance for each name match. `spatial.json` holds alternative targets, larger parent options and reference positions for outlines without a census row. `site/areas.js` chooses the resolution and sums compatible entries for the current year, question and window before painting. CSV exports identify the outline and contributing IDs. Modern Czech approximations leave `outline_year` empty.
- `regional_boundaries.py` prepares `regional-boundaries.json` from the historical county and municipal inventories, GISCO and the same modern national borders used by the atlas. It nodes the edges before simplifying each layout as a coverage. `regional_columns.py` checks supplementary group counts against the original archive tables and writes `regional-groups.json`. The two files are bundled into the map separately from the local census download.
- `regions.json` contains independent archival totals. `heg.json` stores the group vocabulary and rounded weight vectors. `heg.bin` contains changes by year, with a record count followed by pairs of cell-index deltas and vector IDs as unsigned little-endian 32-bit integers. Zero indicates no coverage.
- `modern.bin` stores the modern national borders and matching shoreline from [World Polygons 11.4](https://data.geodata.state.gov/) by the U.S. Department of State. A four-byte `LSIB` header precedes the line records. Each has a one-byte rank (0 for shorelines, 1–3 for national lines), a little-endian 32-bit vertex count and pairs of zigzag-encoded base-128 coordinate deltas from a per-line origin of (0, 0). The coordinate unit is 0.00001 projected degrees. `modernInfo.json` stores the frame, coordinate scale, point counts by country and label offsets. See `modern.py` and `site/modern.js` for processing and zoom-dependent display.
- The other vector layers use integers representing projected angular coordinates multiplied by 10,000. See `geo.py` and `site/map.js` for projection and rendering.
- `geo.py` writes `historicLines.json` at the same precision as the modern national borders. It also retains `borders.json` for the historical line sampling in `audit_historic_borders.py`. Both store the first and last year of each line, its coordinates, and optional indices of segments that trace a modern boundary. [The historical border review](work/Historic-borders.md) describes the seven sources, licenses, date checks, adaptations and limitations. [The source inventory](work/historic-border-sources.csv) records the decisions for each of the 137 dates. `detail.json` and `prov.json` preserve the inner rings of GISta polygons. See the research notes for how the display treats overlap.
- Keep the data attribution, font licenses and the license supplied for hegdata with their respective materials. The data sources have separate terms. The atlas includes noncommercial geographic layers.
