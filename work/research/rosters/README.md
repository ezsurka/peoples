# Full returns and the records that appear on the map

The archive keeps all reporting rows from a source when any of its territory overlaps the atlas. First record each original count, missing value, heading and parent total. Then choose one level of reporting for the map. A county and its towns may describe the same people. Never add those rows together. Keep the source count even when the district crosses the visible edge or the published location cannot be matched reliably.

## Review of earlier imports

The [file index](index.csv) lists 16 source tables, download URLs, both checksums and population checks. Each compressed file contains one UTF-8 CSV. The final column counts records available for mapping across all selectable editions, including the separate Ukrainian table. The comparison below uses the earlier default map inventory. The [browser inventory](../extent/import-audit.csv) lists the separate result after selection. The following counts are observations across different questions and dates.

| Source | Local rows retained | Earlier map observations before geographic selection | Difference |
|---|---:|---:|---:|
| Czechia, 2001 ethnicity | 6,258 | 6,025 | 233 |
| Czechia, 2011 ethnicity | 6,251 | 6,151 | 100 |
| Czechia, 2021 ethnicity | 6,258 | 6,145 | 113 |
| Czechia, 2021 language | 6,258 | 6,100 | 158 |
| Poland, 1921, ten linked tables | 2,077 | 1,445 | 632 |
| Poland, 2002 | 2,479 | 758 | 1,721 |
| Ukraine, 2001 | 29,793 | 29,186 | 607 |
| **Total** | **59,374** | **55,810** | **3,564** |

These differences describe the number of records. They do not measure additional population or land. In particular, Warsaw has one city observation on the earlier map and 26 component rows in the source. The complete files keep both. The 2021 Czech counts include four military areas with a dash for population in each table. Counts from different questions cannot be added.

- **Czechia.** The municipal rows reproduce national populations of 10,230,060 in 2001, 10,436,560 in 2011 and 10,524,167 for each question in 2021. The audit compares each mapped population and the full vector of group counts with the source, preserving the number of times a vector occurs. The old ethnicity files did not store line numbers.
- **Poland.** The [1921 overview](https://pop-stat.mashke.org/poland-census-1921-ethnic/total.htm) contains 17 territorial returns including Warsaw. The complete [province file](poland1921.csv.gz) checks 25,384,474 people and all columns published for every territory. Ten linked files cover 11 of those territorial returns, including both Warsaw entries. Their 2,077 local rows reconcile to 14,993,042 people. A second row on line 17 in Nowogródzkie reports 2,819 people at Lachowicze. Its address includes position 2 on that line. In [2002](https://pop-stat.mashke.org/poland-ethnic-comm2002.htm), all 2,479 municipalities sum to 38,230,080 people. In 1,533 rows the Polish count is undisclosed. The English and Polish headings also disagree on the order of the German and Silesian columns. Both headings and all unpublished cells remain intact. The two 2021 municipal questions already have all 2,477 municipalities and 38,036,118 people each in the atlas inputs.
- **Ukraine.** The [Datatowel source](https://datatowel.in.ua/langlomerator) supplies 29,793 observations and original coordinates. The sum of the population fields is 48,240,638. This is a check on the supplied file. Twelve rows with 15,621 residents have more language responses than residents. The check column flags these rows. The atlas already uses a more detailed source for many settlements in Transcarpathia. A separate source selection includes the 595 overlapping settlement returns, for 29,781 selectable observations. That brings the current total across the 16 files to 56,405 and the difference from all local rows to 2,969. The default map counts each location once.
- **The 44 balanced tables.** The build checks every original row address and every population against the [catalogue](../additional-datasets.csv) and [packed tables](../map/returns.json.gz). The earlier Russian Empire import contained 589 county returns in European Russia and the Vistula provinces. The current inventory includes all 764, bringing the 44 tables to 20,740 rows. The [complete 1897 source](empire1897.csv.gz) contains all 764 in the five territorial sections. They reconcile to 125,640,021 people in every language column. The separate supplement of 40,661 and the subdivisions remain in the file but outside that total. The [control index](controls.csv) records both historical sources.
- **Other recent imports.** The [Czech district register](../map/czechia.csv) includes all 740 districts across five dates, including both Hlučín entries. [Bulgaria in 1956](../map/bulgaria1956.csv) includes 13 districts. The [44 towns](../map/bulgaria1956-cities.csv) are an alternative view. The [Turkish register](../map/turkey1927.csv) has all 391 districts across 63 provinces plus national and subordinate checks. The [1930 Bessarabian returns](../map/bessarabia1930.csv) retain all nine counties, including their Ukrainian portions.

## Turkish province censuses

The [six-table index](../map/turkey.csv) records the source URL, original hash and CSV hash for every census. The 1,004 numeric entries include 383 province rows. For each file, row 2 contains the English headings, row 3 the national control. Keep the 1950 and 1965 lists of places outside the language columns. The **parent** and **level** fields identify the totals to which each return belongs. The national breakdown and the set of provinces independently reproduce the country row. Use either one alone.

The [1965 administrative register](../map/turkey1965-population.csv.gz) cross-checks each province population and all 637 districts. The [district crosswalk](../geometry/turkish-districts.csv) follows the original census affiliations. The full map uses approximate 1945–1965 provinces and preserves 1935 as a separate source while its borders are under review.

## Moldavian ASSR in 1926

The [complete local table](../extent/candidates/moldavia1926.csv.gz) preserves 1,097 source rows from [Moldavia, Statistical materials, Balta, 1928](https://pop-stat.mashke.org/ussr-historic-partial/ussr1926-ethnic-loc-moldavskaja.htm), including the Ukrainian part of this republic. Retain the 11 headers, the republic, Balta city council and 11 districts, 218 council entries, 848 local rows and seven suburban components. The **parent** column identifies the next higher return. The seven components already appear in the two suburban totals at rows 11 and 1022. The **group_row** column links three sets of localities with shared nationality counts. Rows 183–184, 862–863 and 864–867 each balance only when read together. A blank group cell never supplies an estimate for a single place.

The council, district and republic totals agree for every column. This edition and the [USSR summary](https://pop-stat.mashke.org/ussr-ethnic1926.htm) both count 572,339 residents. The Balta edition gives 276,600 Ukrainians and 47,301 Russians. The regional summary gives 277,515 and 48,868. Keep these records as separate editions. Their classification and the original district geography still need review before mapping.

Run `python3 -m research.moldavia1926` to verify the retained table or pass the downloaded HTML as an argument to regenerate it. SHA-256 of the original file is `fd4dc8170bad169bb8050b5646962171d8012e1c0377ae47b50468bc9f04cdeb`.

## Albania

The [complete two tables](../extent/candidates/albania1991.csv) on nationalities in the [INSTAT 1991 yearbook, p. 370](https://www.instat.gov.al/media/6230/vjetari-statistikor-i-shqiperise-1991_.pdf#page=195) use thousands and percentages in table 254 and individual people in table 255. In 1960 the Macedonian line includes the other Yugoslav nationalities as well. The dash in the adjacent column reflects this grouping. The national figures in the atlas agree in 1960 and 1979. In 1989 the 26 existing district returns total 3,182,417 people including 64,816 people in the four minority categories. Their counts agree individually as well. The export checks those totals again. These national tables supply no new districts.

## Poland in February 1946

The [complete nationality supplement](../extent/candidates/poland1946.csv) includes all 37 numeric lines of [GUS, p. XVI](https://statlibr.stat.gov.pl/exlibris/aleph/a22_1/apache_media/473MVL6RCN1X85KD5XQ2KTRRQRC36L.pdf#page=16). The [territorial table on p. 1](https://statlibr.stat.gov.pl/exlibris/aleph/a22_1/apache_media/473MVL6RCN1X85KD5XQ2KTRRQRC36L.pdf#page=17) uses 28 June 1946 boundaries. Source PDF SHA-256 `29c9a32693f0d38a0745db48ee2122bc0fe1f23e06e5dfdf16c87e230d9b77ae`.

Rows marked city or province supply 16 mutually exclusive areas. The former Free City of Gdańsk is a subset, reported twice. A star identifies a province entirely in the recovered lands in the terminology of the source. Warsaw and Łódź cities are separate from their surrounding provinces. The 16 units account for 23,625,435 people and reproduce every nationality column. Note b leaves 304,322 people outside all geographic and nationality subdivisions. Keep them only in the national denominator of 23,929,757. Population transfers were underway. The regional layer already has that observation. The province geography still requires verification before local mapping.

## Soviet republics and regions

The [1926](https://pop-stat.mashke.org/ussr-ethnic1926.htm) and [1939](https://pop-stat.mashke.org/ussr-ethnic1939.htm) archives preserve [740 rows](../extent/candidates/ussr1926.csv.gz) and [490 rows](../extent/candidates/ussr1939.csv.gz). Eight and eleven top-level returns respectively reconcile to 147,027,915 and 170,557,093 people. The Kazakh and Moldavian autonomous republics in 1926 are included in the Russian and Ukrainian totals respectively. Their separate markers share those totals. These early editions contribute regional evidence. Their smaller territories still need historical crosswalks.

The four later files retain every row of each published table, including repeated headings, all 15 republics, regions and urban/rural breakdowns. The first two columns record the HTML row and its class. The repeated headings preserve publication order even where spellings vary. The national, republic, regional and urban/rural figures overlap. Use a single reporting level at a time.

| Original table | Archive | USSR population | Ukrainian SSR | Moldavian SSR |
|---|---|---:|---:|---:|
| [1959](https://pop-stat.mashke.org/ussr-ethnic1959.htm) | [623 rows](../extent/candidates/ussr1959.csv.gz) | 208,826,650 | 41,869,046 | 2,884,477 |
| [1970](https://pop-stat.mashke.org/ussr-ethnic1970.htm) | [599 rows](../extent/candidates/ussr1970.csv.gz) | 241,720,134 | 47,126,517 | 3,568,873 |
| [1979](https://pop-stat.mashke.org/ussr-ethnic1979.htm) | [594 rows](../extent/candidates/ussr1979.csv.gz) | 262,084,654 | 49,609,333 | 3,949,756 |
| [1989](https://pop-stat.mashke.org/ussr-ethnic1989.htm) | [581 rows](../extent/candidates/ussr1989.csv.gz) | 285,742,511 | 51,452,034 | 4,335,360 |

Every national control equals the sum of the 15 republics across all additive columns. The local layer contains the full set of regional headings (166, 184, 181 and 175 rows). See the [row register](../geometry/soviet-regions.csv), [column register](../map/soviet-columns.csv) and [boundary sources](../geometry/soviet-sources.csv). Every plotted vector exhausts its denominator. All 26 Ukrainian reporting areas reconcile each time. In 1959 and 1970 Chișinău and the remainder of the Moldavian SSR are separate rows. Five republics, including Moldova, lack a local breakdown in 1979 and 1989.

The 1959 edition has 55,342 ellipses across the full table and 39 nested columns. Its 88 additive categories give the full population of each region. Named groups are less detailed locally than at republic level. Regional surpluses occur only under Other. The 27 component rows inside regional returns stay separate. One component, the Jewish Autonomous Oblast, names 33 Komi where its parent reports an ellipsis. The separate 1970 rural row 271 falls short by nine people. The 1989 urban/rural rows 41, 42, 44 and 45 differ by one person each. The archive retains all of these rows.

Run `python3 -m research.soviet_tables` to verify all six files, or pass the directory of original HTML tables to rebuild them. To rebuild the polygons, save the inputs under the names in the boundary register, then run `python3 -m research.geometry.soviet /path/to/inputs /path/to/modern.gpkg` from work with NumPy, PyShp and Shapely 2.1. The input checksums pin all feature indices. The compiler tests every republic and each combined edition for overlaps.

## Reading and reproducing the files

In each local table the original header rows label the numbered columns. The **level** field separates geographical totals, reporting units and their finer subdivisions. Source line numbers start at one. Where a physical line contains several records, **position** distinguishes them. The historical control files use the table row ordinal. An ellipsis indicates an unavailable count. A blank padding column has no corresponding source cell. A dash preserves the source convention. Unavailable counts are never interpreted as an ethnic group. The Ukraine file preserves the original fourth field as **source_value** with no demographic interpretation.

Run `python3 -m research.whole_tables` from the work directory to verify the complete files. Each full atlas build also checks every mapped observation against the original source. To regenerate, use `python3 -m research.whole_tables --collect /path/to/atlas-inputs --summaries /path/to/overviews`. The [importer](../whole_tables.py) lists the cache names. The overview directory contains total.htm and empire1897-lang-counties-cities.htm. The source hashes identify the reviewed editions.

Use `python3 -m research.export_rosters /path/to/Full-census-tables.zip` to produce a local copy with uncompressed CSV entries, source references and checksums. Consult each linked publisher for its reuse terms.
