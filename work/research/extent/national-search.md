# District census search across the atlas

This log accompanies the first Czech district import. The [browser inventory](map-coverage.csv) contains the live build inputs. The table below records a search baseline for the 20 present territories in the interactive edition. The four partial countries cover only the selected areas of Italy, Poland, Türkiye and Ukraine. Historical Yugoslavia overlaps its successors and has no separate slot. Regional links, isolated tables and the appearance of an individual historic polygon cannot establish national coverage.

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
| Türkiye (selected area) | 0 | 1880, 1900, 1920, 1940, 1960, 1980, 2000, 2020 | 0 | 1880, 1890, 1900, 1910, 1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020 |
| Ukraine (selected area) | 5 | 1960, 1980, 2020 | 8 | 1950, 1960, 1970, 1980, 1990, 2010, 2020 |
| Kosovo | 6 | 1880, 1900 | 8 | 1880, 1890, 1900, 1910, 1930, 1990, 2000 |

**Change in this pass.** Default Tiles have at least one unit in 114 of 160 twenty-year windows, up from 110. Historic Tiles move from 108 to 112. For ten-year windows the figures rise from 174 to 179 for Tiles and 171 to 176 for Historic Tiles out of 300. Only the Czech entries changed. None of these ratios measures the percentage of land surveyed.

## Source decisions

- **Czech lands.** The [district review](../../../Research-notes.md#czech-district-censuses) accounts for 740 returns and 738 selected observations across five censuses. Four newly populated 20-year windows begin in 1920, 1940, 1960 and 1980. One person differs in the national German and Hungarian columns in 1961. The 1970 district and regional files fail the resident population test. The next 20-year gap is 1880.
- **Czech and Austrian lands, 1880.** [Tomáš Cvrček, Population composition, Cisleithania 1880](https://www.czoernig.com/datasets-1/population-composition%3A-cisleithania-1880) has 359 balanced returns. Sum columns BL–BT against BK in the Aufenthalt_BH sheet. These are language-of-daily-use counts for the eligible population. The 91 Bohemian, 37 Moravian and 10 Silesian rows total 8,218,745. Some districts span present frontiers. The [HistoGIS census inventory](https://histogis.acdh.oeaw.ac.at/shapes/source/detail/210) needs a crosswalk. The atlas archive has two Hohenelbe boundaries active on census day and separate workbook totals for Reichenberg city and countryside. The city polygon is dated 1889. [The 1869 shape file](https://www.czoernig.com/items/civil-districts%3A-czech-lands-1869) predates boundary changes. Check each predecessor and city before assigning totals. For Austria, Hungary’s existing Burgenland returns already contribute to the 1880s.
- **Bulgaria.** In [1956](https://pop-stat.mashke.org/bulgaria-ethnic1956reg.htm) the 13 district totals reconcile to 7,613,709, including every group column. Use only the district rows after the national, urban and rural summaries. Keep the two Sofia units distinct. The automatic map has only 44 city returns. The [1951–1959 district layer](https://services3.arcgis.com/jzslazl8UKsLRsUc/ArcGIS/rest/services/BG_AU_1951_1959/FeatureServer/1) has 13 polygons without overlaps. Check the Stalinski name for Varna and verify each against [yearbook table 5](https://www.nsi.bg/sites/default/files/files/publications/God1958.pdf#page=35). Do not mix the district and city totals. In 1926 the alternative language inventory is broader than automatic ethnicity. The [1992 yearbook tables](https://www.nsi.bg/file/17644/God1994.pdf#page=111) separate towns and villages and lack a complete local roster.
- **Ukraine and Moldova.** The Soviet census tables for [1970](https://pop-stat.mashke.org/ussr-ethnic1970.htm), [1979](https://pop-stat.mashke.org/ussr-ethnic1979.htm) and [1989](https://pop-stat.mashke.org/ussr-ethnic1989.htm) have balanced oblast rows for Zakarpattia, Ivano-Frankivsk, Lviv, Ternopil and Chernivtsi. All five sum to 6,732,493, 7,110,438 and 7,491,014 respectively. These are controls for those five entire oblasts. They cross the selected Galicia and Bukovina borders. Seek smaller reporting districts there. Some [1959](https://pop-stat.mashke.org/ussr-ethnic1959.htm) cells contain ellipses. The Moldavian SSR and its urban and rural subtotals lack a complete district roster in these same files.
- **East Thrace.** [The 1927 language table](https://pop-stat.mashke.org/turkey-lang1927.htm) separates the European districts. The full district rosters of İstanbul and Çanakkale each reconcile to the provincial total in every language column. A candidate set comprises the Edirne, Kırklareli and Tekirdağ provinces, the İstanbul, Bakırköy, Beyoğlu and Çatalca districts, and Eceabat and Gelibolu. These nine rows sum to 1,033,950. Verify boundaries before mapping. The [1935](https://pop-stat.mashke.org/turkey-lang1935.htm), [1945](https://pop-stat.mashke.org/turkey-lang1945.htm), [1950](https://pop-stat.mashke.org/turkey-lang1950.htm), [1955](https://pop-stat.mashke.org/turkey-lang1955.htm), [1960](https://pop-stat.mashke.org/turkey-lang1960.htm) and [1965](https://pop-stat.mashke.org/turkey-lang1965.htm) provincial returns for the three Thracian provinces balance. İstanbul and Çanakkale still require separate European returns. The 1950 table has blank separator columns and a trailing list of towns. Exclude these from arithmetic.

The candidates above have no effect on the published map until they pass the geographic checks. On every import, compare the whole source roster with the selected subset, then verify the exact years, both window lengths and any competing editions in the browser. Preserve a national check separately from the district returns.
