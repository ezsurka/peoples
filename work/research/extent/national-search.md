# District census search across the atlas

This review follows 20 present-day territories in the [browser inventory](map-coverage.csv). The focus determines which datasets to select. Once selected, the map keeps the entire reporting territory, including areas outside the focus. Historical Yugoslavia and the Russian Empire have their own reporting units, so a present-day country's row need not include a historical census that covers some of its land. An individual historic polygon or a regional link cannot establish national coverage.

The first priority is a complete reporting grid for each 20-year window. Search the decades inside those windows next. A blank window is a clear gap. A window with a few cities also needs review. Count only the default **Tiles** here. Year labels indicate the start of non-overlapping calendar periods. The last periods start in 2020 and are still open.

| Territory | 20-year windows with tiles, out of 8 | Starts with no tiles | 10-year windows with tiles, out of 15 | Starts with no tiles |
|---|---:|---|---:|---|
| Albania | 3 | 1880, 1900, 1920, 1940, 1960 | 3 | 1880, 1890, 1900, 1910, 1920, 1930, 1940, 1950, 1960, 1970, 1990, 2000 |
| Austria | 7 | 2020 | 12 | 1940, 2010, 2020 |
| Bosnia and Herzegovina | 6 | 1880, 2020 | 10 | 1880, 1890, 1930, 2000, 2020 |
| Bulgaria | 4 | 1880, 1900, 1960, 1980 | 4 | 1880, 1890, 1900, 1910, 1930, 1940, 1960, 1970, 1980, 1990, 2000 |
| Czech lands | 7 | 1880 | 9 | 1880, 1890, 1900, 1920, 1940, 1970 |
| Greece | 3 | 1880, 1960, 1980, 2000, 2020 | 4 | 1880, 1890, 1910, 1930, 1960, 1970, 1980, 1990, 2000, 2010, 2020 |
| Croatia | 8 | — | 14 | 1930 |
| Hungary | 8 | — | 14 | 1950 |
| Italy | 5 | 1880, 1920, 1940 | 7 | 1880, 1890, 1900, 1920, 1930, 1940, 1950, 1960 |
| Moldova | 5 | 1880, 1900, 1980 | 6 | 1880, 1890, 1900, 1910, 1920, 1940, 1960, 1980, 1990 |
| Montenegro | 7 | 1880 | 11 | 1880, 1890, 1900, 1930 |
| North Macedonia | 6 | 1880, 1900 | 9 | 1880, 1890, 1900, 1910, 1930, 2010 |
| Poland | 5 | 1940, 1960, 1980 | 7 | 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2010 |
| Romania | 8 | — | 14 | 1980 |
| Serbia | 8 | — | 15 | — |
| Slovenia | 7 | 2020 | 13 | 2010, 2020 |
| Slovakia | 8 | — | 13 | 1950, 1960 |
| Türkiye | 3 | 1880, 1900, 1980, 2000, 2020 | 4 | 1880, 1890, 1900, 1910, 1930, 1970, 1980, 1990, 2000, 2010, 2020 |
| Ukraine | 7 | 2020 | 11 | 1960, 1990, 2010, 2020 |
| Kosovo | 6 | 1880, 1900 | 8 | 1880, 1890, 1900, 1910, 1930, 1990, 2000 |

**Windows with at least one unit.** Compared with the [pre-import version](https://github.com/ezsurka/peoplesofeurope/commit/b375830c9614843f232bd17e6ecfa1f048cec016), the Soviet regional series first populates the 1960–79 and 1980–99 windows for Ukraine, and 1940–59 and 1960–79 for Moldova. Ukraine in 1940–59 already had a local map. It now covers the entire 1959 republic instead of part of Transcarpathia. Each country counts once per window regardless of the area covered. The new decade entries start in 1950, 1970 and 1980 for Ukraine, and in 1950 and 1970 for Moldova.

| View | Window | Earlier | With the Soviet regions |
|---|---|---:|---:|
| Pie charts and Tiles, each | 20 years | 117/160 | 121/160 |
| Historic Tiles | 20 years | 116/160 | 120/160 |
| Pie charts and Tiles, each | 10 years | 183/300 | 188/300 |
| Historic Tiles | 10 years | 181/300 | 186/300 |

## Source decisions

- **Albania.** The [1923 settlement register](https://www.instat.gov.al/media/14147/shqiperia-1923_ok.pdf#page=32) breaks population down by religion. Assigning ethnicities to the religious groups would be misleading. [INSTAT tables 254–255](https://www.instat.gov.al/media/6230/vjetari-statistikor-i-shqiperise-1991_.pdf#page=195) confirm the existing 1960 and 1979 national counts and all minority totals across the 26 mapped districts in 1989. [Transcription and checks](../rosters/README.md#albania). The publication gives national aggregates for those three dates. The search for complete local tables continues.

- **Czech lands.** The [district review](../../../Research-notes.md#czech-district-censuses) accounts for 740 returns and 740 selected observations across five censuses. Four newly populated 20-year windows begin in 1920, 1940, 1960 and 1980. One person differs in the national German and Hungarian columns in 1961. The 1970 district and regional files fail the resident population test. The next 20-year gap is 1880.
- **Czech and Austrian lands, 1880.** [Tomáš Cvrček, Population composition, Cisleithania 1880](https://www.czoernig.com/datasets-1/population-composition%3A-cisleithania-1880) has 359 balanced returns. Sum columns BL–BT against BK in the Aufenthalt_BH sheet. These are language-of-daily-use counts for the eligible population. The 91 Bohemian, 37 Moravian and 10 Silesian rows total 8,218,745. Some districts span present frontiers. The [HistoGIS census inventory](https://histogis.acdh.oeaw.ac.at/shapes/source/detail/210) needs a crosswalk. The atlas archive has two Hohenelbe boundaries active on census day and separate workbook totals for Reichenberg city and countryside. The city polygon is dated 1889. [The 1869 shape file](https://www.czoernig.com/items/civil-districts%3A-czech-lands-1869) predates boundary changes. Check each predecessor and city before assigning totals. For Austria, Hungary’s existing Burgenland returns already contribute to the 1880s.
- **Bulgaria, 1910.** The [12 provisional district rows](candidates/bulgaria1910.csv) were transcribed from the [1912 statistical yearbook, table 21, printed page 45](https://www.nsi.bg/file/17355/God1912.pdf#page=75). Read the totals for both sexes in the four kingdom columns. The 102,812 inhabitants of Sofia city are already included in the district of 481,598. The 12 rows and [table 20](https://www.nsi.bg/file/17355/God1912.pdf#page=74) agree on 3,523,367 people reporting Bulgarian, 814,036 reporting other mother tongues and 110 unknown, or 4,337,513 in total. The [earlier provisional edition](https://www.nsi.bg/en/file/17352/God1911.pdf#page=79) used for regional history gives 56 fewer Bulgarian and 21 more unknown. Keep these editions apart. Only the combined other-language count is available by district. Wait for 1910 boundaries before mapping. The territory had a different southern frontier.
- **Bulgaria.** [The 1956 district review](../../../Research-notes.md#bulgaria-in-1956) replaces 44 town returns in Tiles with all 13 districts. Historic Tiles had no districts that cleared the coverage threshold using towns alone. The country return now reconciles to 7,613,709 in both tile views. The 1951–1959 boundaries are approximate. The 44 town returns remain available as pies. In 1926 the alternative language inventory is broader than automatic ethnicity. The [1992 yearbook tables](https://www.nsi.bg/file/17644/God1994.pdf#page=111) separate towns and villages and lack a complete local roster.
- **Moldova.** The [1930 county checks](../../../Research-notes.md#bessarabia-in-1930) reconcile every county and category with the Bessarabian total. Historical Bessarabia overlaps about 89.4% of the modern Moldovan reference area. All nine counties extend to their historical edges. The [full 1926 table for the Moldavian ASSR](candidates/moldavia1926.csv.gz) balances to 572,339 in all 12 administrative units combined. The local and country editions use different group counts. [The audit](../rosters/README.md#moldavian-assr-in-1926) keeps these editions separate until the historic geography and classification are verified.
- **Poland.** The [1946 supplement](../rosters/README.md#poland-in-february-1946) reconciles 14 provinces and two cities to the geographically assigned population. The [1946 overview](https://commons.wikimedia.org/wiki/File:Administrative_division_of_Poland_(1946).svg) identifies cities by markers. Warsaw and Łódź must have separate polygons outside their surrounding provinces’ totals. Check the [June 1946 administrative map](https://commons.wikimedia.org/wiki/File:POLSKA_28-06-1946.png) and the [Łódź city atlas](https://nowa.mapa.lodz.pl/wp-content/uploads/pdf/atlas_miasta_Lodzi/Plansza_58R.pdf) before mapping this edition. The national row stays available.
- **Ukraine and Moldova.** The [six complete Soviet tables](../rosters/README.md#soviet-republics-and-regions) include all republics. The four later censuses supply [706 regional returns](../geometry/soviet-regions.csv) across 50 republic-year grids. Each Ukrainian SSR grid has 26 areas. The Moldavian SSR has two in 1959 and 1970, Chișinău and the remainder. In 1979 and 1989 the republic totals have urban/rural splits only. See [geographic reconstruction and limits](../../../Research-notes.md#soviet-reporting-areas-from-1959-to-1989). The 1926 and 1939 tables retain every source row while local boundaries are under review.
- **Türkiye.** The [1927 census](../../../Research-notes.md#east-thrace-in-1927) supplies 391 districts across 63 provinces. Both tile views group these on 82 comparison areas. The 21 mainland districts of East Thrace serve as a separate check. This placement uses later boundaries and leaves Yalova empty. The [1945, 1950, 1955, 1960 and 1965 censuses](../../../Research-notes.md#turkish-provinces-from-1945-to-1965) supply all 326 province returns once. Their boundaries are reconstructed. The archive retains all 57 returns from 1935 pending a reliable treatment of Hatay and older provincial borders.

Only the verified imports above affect the map. On every import, compare the whole source roster with the mapped records, then verify the exact years, both window lengths and any competing editions in the browser. Preserve a national check separately from the district returns.
