# Additional European census datasets

[Browse the catalogue](https://peoples-of-europe.vercel.app/additional-datasets.html) or open the accompanying HTML file offline. The inventory covers 59 tables and 25,391 place, year and question records. Eastern Europe and the Balkans account for 34 tables and 9,302 records. The 44 balanced tables have 20,740 rows. The full research build checks both tile views for these rows. The public **Map layers → Census table** menu includes editions that intersect the atlas focus. The [boundary workflow](geometry/README.md) records the source editions and grouped areas. Eastern Europe and the Balkans account for 22 of those tables and 5,906 rows. The other 15 tables remain under review. The 20% reporting-land rule still applies.

## Where to start

| Tables | What can be checked now | What still needs work |
| --- | --- | --- |
| [Croatia 2021](https://dzs.gov.hr/print.aspx?id=88&url=print) and [2001](https://pop-stat.mashke.org/croatia-lang2001.htm) | All 556 and 546 municipal mother tongue rows balance and match the atlas ethnicity series by name and population. In 2021 all 17 Zagreb districts reproduce the city row group by group. | Use the period geography. Keep both questions available separately. |
| [Bulgaria 2021](https://pop-stat.mashke.org/bulgaria-lang2021.htm) and [2011](https://pop-stat.mashke.org/bulgaria-lang2011.htm) | All 265 and 264 municipalities match existing census records. The 2021 breakdown balances. | 33 rows have unpublished cells in 2011. Sarnitsa and Velingrad need different geography in the two years. |
| [1897 mother tongue](https://pop-stat.mashke.org/empire1897-lang-counties-cities.htm) | All five territorial sections total 125,640,021 people in 764 county-level returns. 711 match the [historical register](https://github.com/hadjek/ru_emp_adm) by name and population. | RIstat supplies 768 districts. Two returns each combine three subdivisions. Nested towns and a separate non-territorial supplement are outside the district sum. |
| [Ukraine](https://pop-stat.mashke.org/ussr-ethnic1926-ukraine.htm) and [Belarus](https://pop-stat.mashke.org/ussr-ethnic1926-belarus.htm) in 1926 | Ethnicity and language each report 1,023 units in the Ukrainian SSR and 234 in the Byelorussian SSR. Names, administrative levels and population totals agree across both questions. | Only some categories are printed. Rural rows exclude the urban places. Keep them separate when assigning boundaries. |
| [Montenegro 2023](https://pop-stat.mashke.org/montenegro-lang2023sl.htm) | 22 municipalities match atlas records individually. | Review Podgorica, Tuzi and Zeta against the older municipal geography. Preserve suppressed counts. Usual language and mother tongue are separate questions. |

The catalogue has 36 tables for additional years within a series or territory, 11 for additional questions, seven for other geographic levels and five for comparison totals. The [mapped series catalogue](https://peoples-of-europe.vercel.app/census-coverage.csv) gains eight dates. They are 1881, 1891, 1901 and 1911 in Cyprus, 1897 in the European sections of the Russian Empire, 1940 and 1975 in Finland, and 1947 in the Dodecanese. Source URLs were checked for exact duplicates. The same population can still appear in another publication or at a different geographic level.

## Checking the 1897 counties

The full table reconciles the language columns against all five territorial totals. The separate provincial checks below cover European Russia and the Vistula provinces only. That subset has 589 returns and 102,845,117 people. Of those, 554 match the register directly.

The [60 provincial checks](https://peoples-of-europe.vercel.app/1897-provinces.csv) link to the [Demoscope Weekly census tables](https://www.demoscope.ru/weekly/ssp/rus_gub_97.php). For each province, take the total for each full county or equivalent, omitting embedded towns, rural remainders and subtotals. When a label repeats, keep the full territorial row with land area. The sum of the male counts, the sum of the female counts and the overall sum each reproduce their corresponding provincial totals.

All 589 population counts agree with the language table, including cases with spelling variants. Each population is unique within its province. We checked the names as well as the counts. To reproduce unit_counts_sha256, sort the county populations numerically within each province, join their decimal representations with commas and hash the ASCII string without a trailing newline. These checks cover population totals. They do not establish the accuracy of the language breakdown or the extent of the county.

The [35 cases requiring review](https://peoples-of-europe.vercel.app/1897-register-review.csv) have no automatic register link. In 22 cases, the population agrees and the name differs. In seven cases the population differs by one to 90 people. In the remaining six the same three totals appear under different county labels within [Podolia](https://www.demoscope.ru/weekly/ssp/rus_gub_97.php?reg=32) and within [Chernihiv](https://www.demoscope.ru/weekly/ssp/rus_gub_97.php?reg=48). The suggested register rows are leads for manual review. They leave the source files and accepted matches intact.

Two further sources could help check boundaries. The [Ristat historical GIS edition](https://doi.org/10.34894/NQOASN) describes district and provincial geometry for 1897 under dataset-specific terms. The [Heidelberg collection](https://doi.org/10.11588/DATA/10064) describes provincial shapefiles and demographic attributes for 1897 and 1926. We checked the catalogue metadata only. The geometry still requires inspection before use.

## Reading the files

- **additional-datasets.csv** is the catalogue. It gives the census question, geography, original URL, publisher, any further reference, the source SHA-256, the reporting level, notes and results. Six files come from statistical offices. The 53 HTML tables are [Tim Bespyatov’s Population Statistics](https://pop-stat.mashke.org/) transcriptions. References provide context or a route to original publications. Treat transcriptions as secondary evidence and check the original before publication.
- **data/** in a local extract has one CSV per source. Match the filename without its last .csv to the catalogue’s file field. The key is the source filename plus source_row. This is the one-based row number within the named sheet, CSV member or first HTML table, including headers. Preserve code fields as text. Names alone can repeat, including Novigrad in 1961 and several Finnish towns. Historical names and category labels follow the source and may be outdated or offensive.
- **population** is the selected base. All following columns are the published counts at that level. Some populations have age, residence or citizenship restrictions. A dash in the selected editions denotes zero. An ellipsis, a suppression mark or an unpublished cell stays blank. Missing cells and population_minus_known expose incomplete or inconsistent breakdowns. Never assign those residuals to a named group. Age, citizenship, ethnicity, main language, home language and mother tongue are distinct concepts.
- **controls.csv** gives the published value, the sum where every selected value is known and the difference for each population and group. Ordinal zero is the population. A blank comparison means the sum or control is unavailable. The 44 balanced tables pass all row and column checks. The remaining 15 have either unpublished cells, selected groups, excluded populations or differences. A table can have more than one issue. For instance, the Lithuanian 2021 language table has both missing cells and a difference of three people. The Yugoslav 1953 language table sums to the published total, with offsets of +2 and −2 in two categories. No figures have been adjusted to fit.
- **atlas_series**, **atlas_place** and **atlas_tile** record the comparison series and matched identifiers for the five municipal series tested. Each match requires a unique normalized name and identical census population within that series. The matcher also accepts the official spelling, the alternate name, the Croatian city prefix and the 2011 Sofia city label. It rejects duplicate assignments. **register_row** refers to the CSV row of the [1897 register](https://raw.githubusercontent.com/hadjek/ru_emp_adm/master/adm2.csv) because its adm2_id repeats. A match requires the county name and type, the province name and the exact population. Record matches do not establish boundary equivalence.
- **selection** identifies the extraction rule. For simple HTML tables, d means a data row and the suffixes a, b, i and p mark tags found in its first cell. Choose only the levels for that edition. Named rules in read_tables.py handle city totals, composite sections and statistical office files. The English and Welsh sheets omit 11 overlapping language subtotals each. The 2011 extract also omits 18 ward rows with no counts.
- **Reuse** depends on the individual publisher. The hosted catalogue links balanced tables to the map and supplies source links and arithmetic checks. The extracted files are for local review. Check original licences, geographic definitions and attribution before distributing data. The [Nomis 2011](https://www.nomisweb.co.uk/census/2011/qs204ew) and [2021](https://www.nomisweb.co.uk/datasets/c2021ts024) statistics contain public sector information from the Office for National Statistics licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

## From tables to the map

The [methods and credits](../../Research-notes.md#additional-census-tables) explain the reporting units, source-specific limitations, locations and boundary licences. The [comparison by date](coverage-change.csv) uses the atlas at b207328 as the baseline. The intervening guide and translation commits use the same census data. Each row counts distinct locations or displayed polygons in one year and view. A value of zero in the default map can mean that an alternative table is available separately. In particular, the five Yugoslav comparisons and the Slovak district series appear on their own. The map can never add their populations to the smaller units in the same scene.

The checked inputs live in the map directory. The web build needs no network and uses the Python standard library.

- **locations.csv.gz** stores the curated placement for each source and source row. The check on the original label prevents an unnoticed row shift. An atlas link reuses a place identifier from the previous series. An interior location is calculated from a polygon. Other locators refer to GeoNames identifiers, historical Finnish SAPO names, a settlement in a published roster, or manually assigned approximate markers for districts, cities and city quarters. The same seat can locate several reporting units. Location precision should never be inferred from coordinate precision.
- **outlines.json.gz** stores the reference polygons in the same projected coordinates as the atlas, before delta encoding. Each row retains its source code or constituent codes. The 2011 wards use ONS ward identifiers. Local units use GISCO identifiers. Belarus uses geoBoundaries shape IDs. Unit IDs beginning with D belong to this additional inventory. When a later district is used for disjoint city and rural returns, both rows contribute once to the tile. The new and earlier inventories can occupy the same national territory in different views. The browser chooses one at a time. The geometry test checks the new grid against itself and against adjacent countries.
- **categories.json** maps the source heading to an atlas category and an optional new label. The source headings retain the census wording. **returns.json.gz** contains the numeric returns generated from the source extracts and these crosswalks. Two different questions about the same place can share a marker. Each retains its own counts.
- **integrate.py** builds and verifies the additional census rows, without inserting a control total. **site/tables.js** implements question and inventory selection. **test_map.py** opens the selector, exercises each available view and compares unique row IDs and total counts with the catalogue. The timeline and reference tests cover multi-year windows and competing inventories.

## Reproducing the checks

Use Python 3.10+ and openpyxl from the atlas requirements. From the [atlas checkout](https://github.com/ezsurka/peoplesofeurope/tree/main/work/research) run the following commands at the repository root. Choose directories outside the public web build.

~~~sh
python3 work/research/collect.py --cache /tmp/census-input --out /tmp/census-review --download --check
python3 work/research/test_extracts.py /tmp/census-review
python3 work/research/publish.py /tmp/census-review
python3 work/research/integrate.py /tmp/census-review/data
cd work
python3 audit.py
python3 build.py /tmp/map-audit-full.html --audit-input
python3 research/test_map.py /tmp/map-audit-full.html
python3 -m research.map_audit --refresh
python3 -m research.rosters
python3 test_whole_datasets.py
python3 build.py ../index.html
python3 test_fixed.py ../index.html
python3 view_audit.py ../index.html /tmp/map-audit
python3 research/coverage_change.py /tmp/baseline/index.html ../index.html /tmp/coverage-change.csv
~~~

For the last command, build the baseline revision in a separate checkout at /tmp/baseline. The browser and geometry checks require Playwright Chromium and the atlas scientific Python dependencies. Remove --download to use a local cache. The pinned source checksums and register checksum protect against silently using different editions. A provider can change a file or restrict automated access. In that case recover the exact edition from the publisher or review the new file and selection rules before replacing its checksum. Recheck every affected group and boundary.

The standard web build publishes the catalogue from the committed CSV with no external requests. To check a running copy, use the browser test with Playwright and Chromium installed.

~~~sh
python3 work/research/test_catalogue.py http://127.0.0.1:8090/
~~~
