#!/usr/bin/env bash
# Cloudflare Pages build command for secureconfig.ai: bash scripts/pages-build.sh
#
# The site is served from the committed files under site/; this builds nothing. It runs the offline
# integrity gates that must hold for what is deployed, and fails the build (so Pages keeps serving
# the previous deployment) on any failure:
#   - the copied site template files match .baseline/pin.toml;
#   - the site's palette passes the template's contrast gate, .baseline/check_palette.py, pinned by
#     the gate above (mandatory from baseline 1.6.0; secureconfig.ai has no site-palette.css);
#   - the pages under site/ match a fresh build of their sources at the root, and no file lies
#     under site/draft/ (drafts are built on the `draft` branch; main never carries /draft/);
#   - the site is self-contained, only the 404 is noindex, and site/ has no draft entry in any case;
#   - the hosted catalog, site/_redirects and the archives staged in site/downloads/ match the
#     release record (tools/check_hosted.py), read from the committed files only, offline;
#   - every page fits the template page model and site/_headers carries exactly the shared policy;
#   - site/.well-known/security.txt carries the owner's fields.
# On the `draft` branch tools/check_draft.py sets BASE to "/draft/" (the one switch). Then the root
# build check skips exactly the lower-case draft/ subtree (--staged-draft), the staged tree is
# checked against a fresh build at /draft/, the draft baseline copy is held to
# .baseline-draft/pin.toml, and the draft palette passes the 1.17.3 gate in .baseline-draft/.
# At promotion BASE goes back to "/" and these steps switch off.
# It needs bash and Python 3.11 or later (tomllib), and no network.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "Pages build check: python3 is $(python3 --version 2>&1); these gates need Python 3.11 or later (tomllib)." >&2
  exit 1
fi

# The staged-draft switch, read from tools/check_draft.py without running its checks.
base="$(python3 -I -B -c 'import sys; sys.path.insert(0, "tools"); import check_draft; print(check_draft.BASE)')"

python3 -I -B tools/check_baseline_pin.py
python3 -I -B .baseline/check_palette.py --site secureconfig --palettes site/assets/baseline/palettes.css
if [ "$base" = "/" ]; then
  python3 -I -B scripts/build-site.py --check
else
  python3 -I -B scripts/build-site.py --check --staged-draft
  python3 -I -B scripts/build-site.py --check --base "$base" --out site/draft
  python3 -I -B tools/check_draft_baseline.py
  python3 -I -B .baseline-draft/check_palette.py --site secureconfig --palettes site/draft/assets/baseline/palettes.css
fi
python3 -I -B tools/check_draft.py
python3 -I -B tools/check_hosted.py
python3 -I -B tools/check_csp_hashes.py
python3 -I -B tools/check_security_txt.py
echo "Pages build check passed."
