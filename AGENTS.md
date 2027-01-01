# Atlas releases

Unless the user directs otherwise, test completed changes, commit only the relevant files and push to the current branch's configured upstream. Verify the full commit SHA on GitHub.

## Astra 6.3 Max run time

On every day you use Astra 6.3 Max to develop this atlas, refresh the Update log counter before the last build and include the result in that day's Git release. From `work/`, run `python3 -B atlas_runtime.py`. For an isolated release checkout, pass `--project-root` with the original Peoples of Europe workspace. The release entry command also refreshes this snapshot in the original workspace. Repeated refreshes replace the totals for the same tasks.

Check `site/runtime.json` and the displayed total. Commit only the aggregate dates and durations. Never add session files, prompts or account identifiers. Count only verified Astra 6.3 Max project work. Skip inactive days. If the records are unavailable, preserve the last verified snapshot and report the gap. A runtime refresh alone needs no new email announcement.

## Census imports and coverage

Select **whole datasets**. The focus is former Austria-Hungary at its greatest extent, Romania, Moldova and the Balkans including Slovenia, Greece and East Thrace. If any reporting territory intersects it, import the entire source edition at its published reporting level. Include every province file, question and outlying unit, even beyond the focus area. Check boundaries as well as coordinates. A capital or district seat can lie outside an intersecting territory. A shared location alone does not qualify another survey.

Preserve the complete input roster and reconcile row identities, populations and category totals before and after selection. Document unmatched locations, missing cells and competing grids. Retain them as source evidence without fabricating coordinates, spreading totals or counting overlapping observations twice. Add an edition grouping or a source control when a new release is split across files. The focus may guide the initial view and background. Never clip a selected dataset's geometry, search results, coverage links or interactive areas to it.

Run the import checks below and review `work/research/extent/dataset-audit.csv` for the main atlas, regional evidence and comparison maps. Every source-year must be selected in full or excluded in full. Resolve omissions at the importer and keep the original controls.

For changes to census inputs, grouping or map selection, follow [the import checks](README.md#checking-imports-before-release). Verify the actual Pie charts, Tiles and Historic Tiles for the affected years and both window lengths. Report regional evidence separately from local map coverage. Check the territory, question, source roster and denominator before claiming complete coverage. Keep overlapping totals and alternate editions separate. Exercise a fresh load from Coverage on the hosted map.

## Production

1. Before pushing, verify that the existing Vercel project [peoplesofeurope](https://vercel.com/ezsurkas-projects/peoplesofeurope/settings/git) is connected to [ezsurka/peoplesofeurope](https://github.com/ezsurka/peoplesofeurope) with production branch `main`.
2. Push to GitHub and wait for Vercel's automatic production deployment of that exact commit to reach `READY`. Keep the existing project and domain. Do not substitute a manual deployment unless the user explicitly requests one.
3. Confirm that [the public atlas](https://peoples-of-europe.vercel.app/) serves that deployment. Reproduce the requested behavior there in a fresh browser session before reporting the change as live.

If the link is missing, no deployment starts, the build fails or an older release is still served, investigate and fix the cause within the authorized scope. Report any remaining blocker and distinguish the GitHub commit from the live version.
