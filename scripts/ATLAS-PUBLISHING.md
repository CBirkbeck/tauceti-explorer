# Publishing the Atlas

The public Atlas job is `Tau Ceti progress`. It fetches current Tau Ceti
data into its temporary runner, verifies both views on desktop and mobile
(including the offline download), then stages an explicit file list outside
the checkout. It never saves fetched roadmaps, uploads the checkout, or
commits raw data. The separate key-definition and paper-item catalogues
are kept; they do not serve roadmap documents.

## First deploy from GitHub Actions

1. Confirm the `atlas-pages-preview` artifact on the PR. Both views, both
   catalogues, and absence of legacy raw paths must pass before switching.
2. After the workflow lands on main, switch **Settings → Pages → Source**
   to **GitHub Actions**. Set the repository Actions variable
   `ATLAS_PUBLISH=true`. Only main can deploy, even if this variable is set.
3. Dispatch **Tau Ceti progress** on main and inspect the deployment. Verify
   site root, `tauceti/`, `definitions.html`, and `items.html`. Request
   `data/atlas.json`, `data/tauceti-progress.json`, `data/tauceti-readmes.json`,
   and a known legacy roadmap URL; all must return 404. Inspect the page's
   manifest to confirm `namesOnly: true` before declaring the release live.

The checkout remains the campaign source. Branch-root Pages publishing
would re-expose source paths, so roll back by redeploying a previously
validated names-only package, not by switching back to the branch root.
