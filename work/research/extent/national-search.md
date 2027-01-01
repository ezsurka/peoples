# District census search across the atlas

This log accompanies the Czech, Bulgarian and East Thracian district imports. The [browser inventory](map-coverage.csv) contains the live build inputs. The table below records a search baseline for the 20 present territories in the interactive edition. The four partial countries cover only the selected areas of Italy, Poland, Türkiye and Ukraine. Historical Yugoslavia overlaps its successors and has no separate slot. Regional links, isolated tables and the appearance of an individual historic polygon cannot establish national coverage.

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
| Italy (selected area) | 5 | 1880, 1920, 1940 | 7 | 1880, 1890, 1900, 1920, 1930, 1940, 1950, 1960 |
| Moldova | 3 | 1900, 1920, 1940, 1960, 1980 | 4 | 1880, 1900, 1910, 1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990 |
| Montenegro | 7 | 1880 | 11 | 1880, 1890, 1900, 1930 |
| North Macedonia | 6 | 1880, 1900 | 9 | 1880, 1890, 1900, 1910, 1930, 2010 |
| Poland (selected area) | 5 | 1940, 1960, 1980 | 7 | 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2010 |
| Romania | 8 | — | 14 | 1980 |
| Serbia | 8 | — | 15 | — |
| Slovenia | 7 | 2020 | 13 | 2010, 2020 |
| Slovakia | 8 | — | 13 | 1950, 1960 |
| Türkiye (selected area) | 1 | 1880, 1900, 1940, 1960, 1980, 2000, 2020 | 1 | 1880, 1890, 1900, 1910, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020 |
| Ukraine (selected area) | 5 | 1960, 1980, 2020 | 8 | 1950, 1960, 1970, 1980, 1990, 2010, 2020 |
| Kosovo | 6 | 1880, 1900 | 8 | 1880, 1890, 1900, 1910, 1930, 1990, 2000 |

**Windows with at least one unit.** East Thrace adds the 1920–1939 window and the 1920s to all three views. These totals count each territory once per window. They cannot establish how much of a territory a survey covers.

| View | Window | Before Czech and Bulgarian imports | After those imports | With East Thrace |
|---|---|---:|---:|---:|
| Tiles | 20 years | 110/160 | 114/160 | 115/160 |
| Historic Tiles | 20 years | 108/160 | 113/160 | 114/160 |
| Tiles | 10 years | 174/300 | 179/300 | 180/300 |
| Historic Tiles | 10 years | 171/300 | 177/300 | 178/300 |

## Source decisions

- **Czech lands.** The [district review](../../../Research-notes.md#czech-district-censuses) accounts for 740 returns and 738 selected observations across five censuses. Four newly populated 20-year windows begin in 1920, 1940, 1960 and 1980. One person differs in the national German and Hungarian columns in 1961. The 1970 district and regional files fail the resident population test. The next 20-year gap is 1880.
- **Czech and Austrian lands, 1880.** [Tomáš Cvrček, Population composition, Cisleithania 1880](https://www.czoernig.com/datasets-1/population-composition%3A-cisleithania-1880) has 359 balanced returns. Sum columns BL–BT against BK in the Aufenthalt_BH sheet. These are language-of-daily-use counts for the eligible population. The 91 Bohemian, 37 Moravian and 10 Silesian rows total 8,218,745. Some districts span present frontiers. The [HistoGIS census inventory](https://histogis.acdh.oeaw.ac.at/shapes/source/detail/210) needs a crosswalk. The atlas archive has two Hohenelbe boundaries active on census day and separate workbook totals for Reichenberg city and countryside. The city polygon is dated 1889. [The 1869 shape file](https://www.czoernig.com/items/civil-districts%3A-czech-lands-1869) predates boundary changes. Check each predecessor and city before assigning totals. For Austria, Hungary’s existing Burgenland returns already contribute to the 1880s.
- **Bulgaria, 1910.** The [12 provisional district rows](candidates/bulgaria1910.csv) were transcribed from the [1912 statistical yearbook, table 21, printed page 45](https://www.nsi.bg/file/17355/God1912.pdf#page=75). Read the totals for both sexes in the four kingdom columns. The 102,812 inhabitants of Sofia city are already included in the district of 481,598. The 12 rows and [table 20](https://www.nsi.bg/file/17355/God1912.pdf#page=74) agree on 3,523,367 people reporting Bulgarian, 814,036 reporting other mother tongues and 110 unknown, or 4,337,513 in total. The [earlier provisional edition](https://www.nsi.bg/en/file/17352/God1911.pdf#page=79) used for regional history gives 56 fewer Bulgarian and 21 more unknown. Keep these editions apart. Only the combined other-language count is available by district. Wait for 1910 boundaries before mapping. The territory had a different southern frontier.
- **Bulgaria.** [The 1956 district review](../../../Research-notes.md#bulgaria-in-1956) replaces 44 town returns in Tiles with all 13 districts. Historic Tiles had no districts that cleared the coverage threshold using towns alone. The country return now reconciles to 7,613,709 in both tile views. The 1951–1959 boundaries are approximate. The 44 town returns remain available as pies. In 1926 the alternative language inventory is broader than automatic ethnicity. The [1992 yearbook tables](https://www.nsi.bg/file/17644/God1994.pdf#page=111) separate towns and villages and lack a complete local roster.
- **Ukraine and Moldova.** The Soviet census tables for [1970](https://pop-stat.mashke.org/ussr-ethnic1970.htm), [1979](https://pop-stat.mashke.org/ussr-ethnic1979.htm) and [1989](https://pop-stat.mashke.org/ussr-ethnic1989.htm) have balanced oblast rows for Zakarpattia, Ivano-Frankivsk, Lviv, Ternopil and Chernivtsi. All five sum to 6,732,493, 7,110,438 and 7,491,014 respectively. These are controls for those five entire oblasts. They cross the selected Galicia and Bukovina borders. Seek smaller reporting districts there. Some [1959](https://pop-stat.mashke.org/ussr-ethnic1959.htm) cells contain ellipses. The Moldavian SSR and its urban and rural subtotals lack a complete district roster in these same files.
- **East Thrace.** The [1927 census review](../../../Research-notes.md#east-thrace-in-1927) checks the entire Turkish district table. All 21 mainland districts contribute once to each view. [Table IV](https://kentstratejileri.com/wp-content/uploads/2023/10/28-tesrinievvel-1927-umumi-nufus-tahriri.pdf#page=521) explains why the published European section has a different extent. The [1935](https://pop-stat.mashke.org/turkey-lang1935.htm), [1945](https://pop-stat.mashke.org/turkey-lang1945.htm), [1950](https://pop-stat.mashke.org/turkey-lang1950.htm), [1955](https://pop-stat.mashke.org/turkey-lang1955.htm), [1960](https://pop-stat.mashke.org/turkey-lang1960.htm) and [1965](https://pop-stat.mashke.org/turkey-lang1965.htm) provincial returns for the three Thracian provinces balance. İstanbul and Çanakkale still require separate European returns. The 1950 table has blank separator columns and a trailing list of towns. Exclude these from arithmetic.

Only the verified imports above affect the map. On every import, compare the whole source roster with the selected subset, then verify the exact years, both window lengths and any competing editions in the browser. Preserve a national check separately from the district returns.
