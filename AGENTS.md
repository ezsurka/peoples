# Atlas releases

Unless the user directs otherwise, test completed changes, commit only the relevant files and push to the current branch's configured upstream. Verify the full commit SHA on GitHub.

For production releases, follow these steps.

1. Before pushing, verify that the existing Vercel project [peoples-atlas](https://vercel.com/ezsurkas-projects/peoples-atlas/settings/git) is connected to [ezsurka/peoples](https://github.com/ezsurka/peoples) with production branch `main`.
2. Push to GitHub and wait for Vercel's automatic production deployment of that exact commit to reach `READY`. Keep the existing project and domain. Do not substitute a manual deployment unless the user explicitly requests one.
3. Confirm that [the public atlas](https://peoples-of-europe.vercel.app/) serves that deployment. Reproduce the requested behavior there in a fresh browser session before reporting the change as live.

If the link is missing, no deployment starts, the build fails or an older release is still served, investigate and fix the cause within the authorized scope. Report any remaining blocker and distinguish the GitHub commit from the live version.
