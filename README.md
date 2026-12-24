# Census Lens

[Open Census Lens](https://coolcode.ca/census-lens/)

<!-- coolcode:guide -->
Open **Home growth** for Langley and Halifax, or choose **Both Langleys**. Compare total private dwellings, then only those occupied by usual residents. The earlier counts follow the boundaries used by the later census.
Search Langley and switch between the district municipality and the city. The 2021 Census reports 132,603 residents in the district municipality and 28,963 in the city. Compare either one with Halifax Regional Municipality, then select median age or the tenant share.
Metropolitan age profiles compare July 1 population estimates for children and seniors year by year on 2021 boundaries. The 2026 Census release calendar lets you find a topic and save one planned 2027 release or all seven dates to your calendar.
In Poland, compare the town of Bochnia with the rural municipality of the same name. Switch from the share of residents aged 0–14 to the number of residents aged 70 or more, then download both histories.
In Japan, compare Fukuoka and Kitakyushu. Both added households between the 2020 and 2025 censuses, but Kitakyushu lost 35,437 residents. Search in Japanese or English and export both places.
<!-- /coolcode:guide -->

Compare any two geographies across the country. The national release includes the country, provinces, territories, census subdivisions, metropolitan areas, agglomerations and their published parts. Search multiple words or a geographic identifier. A place’s full census designation and DGUID appear together in the picker. The source-profile links open the original geography and all census characteristics. You can choose a featured indicator, filter the table by topic, and export the comparison including source symbols.

Use **Copy comparison link** to reopen both geographies, the featured indicator and the table topic. The link includes the selected identifiers and topic but omits the text typed into the place searches.

The 16 indicators include population and growth from 2016 to 2021, housing counts, density, median age, average household size, household income, tenure, rented shelter costs, official-language knowledge, immigration and education. Income values refer to 2020. Percentages use the published rate for the characteristic, including its specific denominator. Education covers people 15 and older in private households. The difference uses percentage points when the featured indicator is a percentage. Geographic parts, metropolitan areas and municipal boundaries can overlap.

The importer selects Statistics Canada characteristic identifiers from the 2021 Census Profile bulk files 001, 002 and 016–028. It retains the reported total count or rate cell, suppression symbols, geographic quality flag and short/long-form total non-response rates. Missing cells stay blank in the CSV export. Census counts can reflect rounding or incomplete enumeration. Consult the linked profile for the full notes on a geography. The source check runs quarterly.

[Statistics Canada Census Profile, 2021 Census of Population, catalogue 98-316-X2021001](https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/index.cfm?Lang=E) · [Bulk download files](https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/details/download-telecharger.cfm?Lang=E) · [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence).

## Population of Polish municipalities

[Open the Poland comparison](https://coolcode.ca/census-lens/poland/). Find a municipality by name, province or BDL ID. Choose a reference year and a measure for the annual comparison. The comparison link contains the two identifiers, year and measure. Search text stays in your browser. CSV downloads cover all displayed years. Import the BDL ID as text to keep leading zeros.

Source data from [Statistics Poland, Local Data Bank (BDL), P2137](https://bdl.stat.gov.pl/api/v1/subjects/P2137?lang=en), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). CoolCode selects the years from 2020 and reshapes the observations for whole municipalities. The three variables count all residents (72305), children aged 0–14 (454048) and residents aged 70 or more (72240). The reference date is 31 December. All shares are calculated by CoolCode. BDL identifiers preserve leading zeros. Subdivisions of municipalities are excluded. Missing years stay blank and a municipality that changes type can have separate identifiers.

The [Poland refresh](.github/workflows/api-refresh.yml) runs Mondays at 11:37 UTC or on demand on main. Supply the registered [BDL](https://api.stat.gov.pl/Home/BdlApi?lang=en) client ID as the GitHub Actions repository secret `PL_BDL_CLIENT_ID`. Only the collector receives the credential. BDL allows public access, so a valid response must also show a remaining quota above the [anonymous limit](https://bdl.stat.gov.pl/bdl/pdf_files/User_guide_BDL.pdf#page=11). Each annual municipal sum must match the corresponding national count. A failed check retains the prior edition, publishes a limited status to `api-health.json` and marks the workflow unsuccessful. The Pages input `bdl_only` skips the independent Canadian collectors when publishing that check.

Each check verifies the source metadata, live national counts and at least one page of municipal figures for each measure. For an unchanged edition, the collector also reloads the oldest complete series, rotating through all three. A changed edition requires full retrieval. Stored series older than 23 days cannot be reused. An interrupted upstream request can leave a completed, reconciled series in the workflow cache for a retry within two days. A retry still checks the live source edition and counts. The initial 70+ series came from the same official public BDL pages and passed the same verification.

## Population and households in Japan

[Compare Fukuoka with Kitakyushu](https://coolcode.ca/census-lens/japan/?a=40130&b=40100). Search by Japanese or Romanized name, prefecture or five-digit municipal code. Compare both changes with Japan and the two prefectures, or filter to the 637 places that gained households while losing residents. Shared links contain only the two area codes. The comparison CSV includes both dates, changes, credits and the check time.

CoolCode adapted the Statistics Bureau of Japan’s 2025 Population Census, published 29 September 2026. [Workbook 1-1](https://www.e-stat.go.jp/en/stat-search/files?stat_infid=000040506651) supplies Japanese names and current municipal codes. [e-Stat table 1-1-3, 0004065882](https://www.e-stat.go.jp/en/stat-search/database?statdisp_id=0004065882) supplies English labels, readjusted 2020 counts and five-year changes. This service uses API functions from e-Stat, however its contents are not guaranteed by government. [Terms of use](https://www.e-stat.go.jp/en/terms-of-use) · [API terms](https://www.e-stat.go.jp/api/en/terms-of-use).

The dates are 1 October 2020 and 1 October 2025, using 2025 boundaries. Add the signed change to the readjusted baseline to recover each 2025 count. Divide the change by the baseline for the five-year percentage. Futaba’s 2020 cells have dashes, so the comparison omits its baselines and percentages. The workbook independently gives 211 residents and 160 households there for 2025. Household totals include institutional households. A count of households does not measure homes built or occupied housing units.

The index covers 1,741 municipalities including Tokyo’s 23 special wards. It excludes the combined Tokyo ward area, wards within designated cities and overlapping areas as of 2000. The importer checks the workbook sequence and English labels, then sums baseline counts and changes within each prefecture and across all 47 prefectures. The totals must match the published national rows. To regenerate the index offline, download the workbook and save the English table metadata page above, then run `python3 scripts/japan_index.py table.xlsx table.html > candidate.json`. Review changes before replacing the committed edition. The workbook is a bootstrap source and an independent check of both 2025 counts.

The [weekly refresh](.github/workflows/api-refresh.yml) checks e-Stat and Statistics Poland on Mondays at 11:37 UTC. For Japan alone, dispatch on main with `japan_only`. Only the e-Stat collector receives the repository Actions secret `ESTAT_APP_ID`. It requests one complete table, refuses redirects and never saves the raw response. A failed check retains the previous edition and marks the workflow unsuccessful after publishing a status in [api-health.json](https://coolcode.ca/census-lens/api-health.json). The date of an API check is distinct from the census date. The workbook bootstrap does not count as a successful API check.

## Refresh and development

The committed edition builds offline. The scheduled workflow retrieves all selected observations from Statistics Canada’s Census Profile SDMX service and separately downloads the metropolitan age estimates. It checks and publishes when both products pass. Choose **full_bulk_download** on a manual run to rebuild the profile from the ZIP archives instead. Source retrieval dates are separate from the observation periods. A failed refresh leaves the last published edition available.

Run `python3 scripts/profile_sdmx.py` to verify the saved edition, `python3 scripts/refresh.py` to download and rebuild all bulk profile files, `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests` and `python3 scripts/build.py` to check and build. Preview using `python3 -m http.server --directory dist`. Run `python3 tests/browser_smoke.py` and `python3 tests/browser_poland.py` after installing the test-only Playwright dependency and its Chromium browser.

<!-- schedule-reliability -->
## Schedule reliability

Public GitHub repositories can have scheduled workflows disabled after 60 days of inactivity. A separate weekly [schedule guard](.github/workflows/schedule-guard.yml) calls GitHub's enable-workflow API for an explicit list of refresh workflows and itself. It can restore workflows disabled for inactivity, preserves manually disabled workflows, and runs independently of collection failures.

This is an interim mitigation, not a scheduling guarantee: GitHub does not document active-workflow renewal as a permanent exemption, and scheduled runs can be delayed or dropped. The independent scheduler on our Linux server triggers overdue refreshes and checks published freshness; its code and current target list live in [the hub repository](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog). The guard does not collect data, create dummy commits, or change source/check timestamps; successful collection and published data freshness still need monitoring.
<!-- /schedule-reliability -->

Canadian source requests are bounded by time and size. The bulk importer stops if the server explicitly requests a browser challenge. For transport errors and other 403/429/server responses, the collector tries the same public URL with curl (installed on GitHub runners and optional locally). TLS verification remains enabled. A successful download and the existing data validation must both pass before a successful check is recorded. If both fail, the previous publication keeps its original dates.

Changes to the SDMX checker exercise both profile verification and the metropolitan age estimate download on GitHub. Uploads of a changed bulk edition or status also trigger SDMX verification before publication. UI-only pushes still build offline.

The quarterly check uses the [official 2021 Census Profile SDMX service](https://www12.statcan.gc.ca/wds-sdw/2021profile-profil2021-eng.cfm). It compares the DGUIDs, geographic types and names, geographic quality flags, short- and long-form nonresponse rates, selected totals and rates, and publication symbols with the bulk edition. Counts and rates use distinct SDMX statistic IDs. The public status records the actual API verification timestamp in `checked_at`, along with counts and the digest of the bulk snapshot verified. `retrieved` keeps the original bulk download or local import date.

The official API marks some blank immigrant-share cells “E” (use with caution), while the bulk release marks the same cells “...” (not applicable). The checker counts and discloses this specific difference. All other flag changes, missing series, duplicate observations, changed values and changed geography membership stop publication. The bulk release remains the source displayed by the tool. A substantive change calls for a new full bulk import and another SDMX verification.

## Check bulk access before a rebuild

Statistics Canada supplied a [direct Open GC link for archive 001](https://www12.statcan.gc.ca/open-gc-ouvert/2021/CSV/98-401-X2021001_eng_CSV.zip). Use the manual **Check the direct Census Profile ZIP** workflow on GitHub or run `python3 scripts/refresh.py --check-001` to request just that ZIP. The check reports the archive size and file names, reads the profile CSV and validates all 16 selected indicators for Canada and the 13 provinces and territories. It leaves the edition and its dates untouched. A successful check covers that file and that network only.

The full download uses the same direct link for 001. Until the other filenames are confirmed, 002 and 016–028 still use the original download handler. GitHub runners have received HTTP 403 from that handler, and the direct link can also return a challenge. If that happens, keep the previous edition and use the browser import below when a rebuild is needed. Quarterly verification continues through SDMX.

To recover from a machine with public source access, run `python3 scripts/refresh.py`, run the tests and build above, then commit `web/data/edition.json.gz` and `web/data/status.json` together. Keep the actual acquisition date; do not advance it after a failed download.

## Publish files downloaded in your browser

The existing local importer reads **all 15** official ZIPs: `001`, `002`, and
`016` through `028`. Download each through your browser from the bulk download
links in the [shared manual-import guide](https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/manual-data-import.md#census-lens).
Keep the contents zipped. Copy the ZIPs into one directory, naming each file exactly
its three-digit code **without a `.zip` suffix**, for example
`/root/coolcode-imports/census/001`.

Use files freshly downloaded on the **same UTC date as the import**: this existing
collector records the import day's UTC date as `retrieved`. It cannot accept a separate
historical acquisition date. Do not use it to stamp an old saved download as newly
retrieved. The observation years remain 2016/2021 regardless of the download date.

From an up-to-date checkout, run these commands one at a time and stop if any fails:

```sh
git pull --ff-only
python3 scripts/refresh.py --source-dir /root/coolcode-imports/census
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
git diff -- web/data/status.json
git status --short
git add web/data/edition.json.gz web/data/status.json
git commit -m 'Import verified browser-downloaded Census Profile files'
git push origin main
```

On Windows with Git, Python and Node installed, use `py` instead of `python3`
and a quoted Windows path for the source directory. Use your existing GitHub login
for the push. The raw ZIPs stay outside the repo; commit only the two validated output
files together. The collector checks all inputs and its required geography checks
before replacing the snapshot.

A push containing an imported bulk edition or its status verifies the figures through SDMX, then runs the tests and publishes. Check the [Pages run](https://github.com/jsdyer/census-lens/actions/workflows/pages.yml)
and the live [status metadata](https://coolcode.ca/census-lens/data/status.json).
Manual workflow runs perform fresh SDMX verification unless the full bulk download is selected. The next routine SDMX verification checks the imported edition against the publisher.

## Annual metropolitan age profiles

The [age directory](https://coolcode.ca/census-lens/ages/) groups areas by the
larger age group in the latest complete year. Ties use the original counts.
Areas without a complete estimate for that year appear separately. The place
chart switches between shares of all residents and headcounts. Each bar links
to its source row. The CSV retains the geography code, missing cells, table
URL and retrieval date. A change in which group leads is reported only for
consecutive years. Comparable areas are the four closest unrounded shares
aged 65 or older in the same year. These calculations use the existing
Statistics Canada table 17-10-0148-01 edition on fixed 2021 boundaries.

Run `python tests/browser_ages.py` after building to check the directory,
chart alignment and evidence download with and without JavaScript.

On December 24, 2026, we checked all seven dates against the [Statistics Canada schedule (PDF)](https://www.statcan.gc.ca/sites/default/files/documents/2026-09/census-2026-key-content-release-schedule.pdf). The age and dwelling types release moves to May 6, 2027 in both downloads. Update any copy of the old event in your calendar.

Update the dated rows and review date in `web/2026-release-calendar.html` when Statistics Canada revises its schedule. Keep the row IDs stable for shared date links, check the shortcuts and update the plain-language terms in `web/calendar.mjs`. Countdown labels use Eastern calendar dates and never infer that a release actually happened. The offline build derives the combined calendar and individual downloads from those rows, preserving event IDs. The page highlights the next scheduled date in Eastern time. This highlight does not verify publication.

## Community growth, capture history and 2026 product watch

[Compare both Langleys](https://coolcode.ca/census-lens/growth/#left=5915001&right=5915002) or [Langley and Halifax](https://coolcode.ca/census-lens/growth/). The population, total private dwelling and occupied private dwelling pairs come from [Statistics Canada table 98-10-0002](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810000202), under the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence). Adapted without endorsement. The 2021 edition covers 5,161 subdivisions, all provinces and territories and Canada. It uses the paired 2016 observations published with 2021, preserving their boundary adjustments, corrections, symbols and enumeration flags. The growth gap is the percentage change in dwellings less the percentage change in residents. A missing count or zero denominator has no rate. Each rank uses a positive base and excludes incomplete and caution observations. Occupancy cannot establish vacancies.

The first 2026 counts are scheduled for **February 10, 2027**. The weekly job downloads the current table and metadata, checks national totals, scans the Statistics Canada WDS product catalogue for new census tables with reference years from 2026 and fingerprints the [release poster](https://www.statcan.gc.ca/sites/default/files/documents/2026-09/census-2026-key-content-release-schedule.pdf). It preserves changed product lists and count tables by digest under `web/data/growth/`. The capture records show the original ZIP digest and collection time separately. Earlier comparisons use the selected file. Unchanged downloads update the check time. The discovery list covers WDS tables, so additional releases published elsewhere require separate review.

To extend, edit `growth.json`. Defaults use census geocodes. Review the new table URL, fields, geography note definitions, adjusted counts, publication scope and paired periods before adding its eight-digit product ID, later census year and minimum row count to `products`. Review the year-specific code mapping in `scripts/growth.py` and the user-facing notes. Reject unrecognized symbols. Verify any cross-boundary replacements before reusing older place codes. Update the poster, release date, selected presets, calendar and defaults as appropriate. Treat the next Census as pending until the table is reviewed. Retain earlier editions and the original list of product IDs.

Run `python3 scripts/growth.py`, review the updated status and archive, then run the development checks above plus `python3 tests/browser_growth.py`. Commit the validated captures, config, tests and code to main. To refresh without code changes dispatch the **Archive community growth and watch for census releases** workflow. Its weekly job validates files and builds offline before committing the growth directory and dispatching Pages with `bdl_only=true` to publish the saved release. An upstream failure leaves the previous deployment in place.
