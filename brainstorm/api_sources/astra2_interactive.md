# Interactive sources for the Bangkok taxi-share thesis

**Best browser pilot:** Overture Maps Explorer has a documented, public GeoJSON export and explicit data licences. BangkokRoad offers a more locally specific interactive question, but its road-level attributes and reuse terms are less certain. BEM yielded the strongest immediately usable station record. None is a confirmed standalone pass under a strict reading of “needs Playwright.” Overture also distributes files, BangkokRoad may expose the same records through ArcGIS, and BEM serves HTML.

Checks on 2 December 2026 used public web pages and unauthenticated HTTP from the Windows workspace. **VERIFIED** means the result below was observed. **UNVERIFIED** flags documentation-only behaviour, licensing questions, or untested coverage. Effort estimates refer to collecting a usable camera covariate.

## Top three picks

### 1. Overture Maps Explorer — nearby taxi destinations

- **VERIFIED access.** The Explorer returned HTTP 200 without a key. Raw HTML contained the title `Overture Explorer` and Next.js scripts, with no Bangkok place rows. The publisher describes a public, account-free export and lists CDLA Permissive 2.0 and Apache 2.0 for Places, with source-specific licences. Preserve the release, source and applicable notices with the extract. [Explorer](https://explore.overturemaps.org/) · [Places guide and licensing](https://docs.overturemaps.org/guides/places/)
- **Interactive, M. UNVERIFIED end-to-end.** Pan to a camera area, enable only Places and choose *Download Visible*. Playwright would operate the rendered map and capture the download. This is a genuine interactive collection path. The publisher also documents direct GeoParquet access. The documented record shape includes `id`, `geometry`, `taxonomy.primary` and `confidence`. No Bangkok feature, download or numeric UI rate limit was verified. [Explorer workflow](https://docs.overturemaps.org/getting-data/explore/) · [Alternative access](https://docs.overturemaps.org/getting-data/)
- **Coverage and spatial join.** Use the release as a static inventory of demand generators. No verified 25–31 August venue status, opening-hour history or footfall. Count distinct place IDs in a 500 m camera buffer, by destination type such as hotel, hospital or shopping centre. Export a viewport containing the entire buffer, then apply the actual distance filter in DuckDB. Retain missing or partial exports as unknown. Places coverage can vary between commercial centres and peripheral roads.

### 2. BangkokRoad — BMA roads, streets and alleys

- **VERIFIED access and example.** BMA links a public ArcGIS Experience. Its item metadata returned HTTP 200 without a key and included `title = ระบบรายงานข้อมูล ถนน ตรอก ซอย`, `type = Web Experience`, `access = public` and `licenseInfo = null`. The experience contains a three-view switch and embedded dashboards. One dashboard configuration contains the field reference `{field/ROAD_NAME}`. This establishes a road-name field, not a road observation. [BMA service page](https://webportal.bangkok.go.th/cpud/page/sub/24994) · [Experience](https://cpudgiportal.bangkok.go.th/portal/apps/experiencebuilder/experience/?draft=true&id=f63e667566ef4ce3b5ea42d7d567f7dc&page=home&views=view_2) · [Item metadata](https://cpudgiportal.bangkok.go.th/portal/sharing/rest/content/items/f63e667566ef4ce3b5ea42d7d567f7dc?f=json)
- **Interactive, M–L. UNVERIFIED road-level extract.** Select the road view, locate a pilot camera, then read the selected road and any explicit classification from its popup. Verify the segment against the camera name at junctions. Road width, lane count, direction, quotas and permission for automated reuse were unverified. The municipal page limits coverage to BMA responsibility. An unmatched major road must stay unknown. If a public licensed feature layer serves the same fields, classify that collection as a simple source.
- **Coverage and spatial join.** Treat the road inventory as static with unverified August vintage. An explicit road class, if available, would let the team compare near and far cameras on similar corridors. A road name alone is insufficient for that comparison. Proceed beyond a one-camera pilot only if the popup supplies a useful attribute and the layer’s reuse terms are established.

### 3. BEM MRT station pages — exits, interchanges and destinations

- **VERIFIED access and example.** The Blue Line Chatuchak Park page returned HTTP 200 without authentication. The station page identifies BL13, exit 1 serving Chatuchak Weekend Market, exits 2 and 3 mentioning Mo Chit BTS, and exit-specific bus lists. The details are readable as HTML despite the station selector. **Simple, S**, and suitable for the three-source route. [BEM station record](https://metro.bemplc.co.th/Line-Maps?Line=1&Station=13&lang=en)
- **Coverage and spatial join.** Map the nearest MRT station to its operator station code, then attach flags such as rail interchange or named market at an exit. Keep BTS-only stations outside BEM coverage. The page describes static station features and gives no verified August service history. An exit number or landmark cannot supply entrance coordinates. The interchange flag tests whether a few transfer hubs drive the near-camera average.
- **UNVERIFIED restrictions.** No numerical quota or explicit automated reuse permission was established. One request per unique station would avoid querying once per camera. Retain derived flags and source URLs. The page’s bus-route lists should not be treated as observed service during the camera week.

## Other candidates

- **BMA Traffic CCTV viewer — UNVERIFIED.** Useful if the viewer exposes viewing direction or road approach that the supplied camera table lacks. Existing camera IDs and coordinates alone add no new explanatory variable.
- **Wongnai / Tripadvisor restaurant maps — UNVERIFIED.** Venue density could measure destination concentration. Coordinate completeness, reproducible result ordering and permission to automate the listings remain unresolved. Overture offers a licensed export for the same covariate.

## Rejected for this analysis

- **Google Maps Popular Times — VERIFIED metric mismatch.** The weekday/hour profile averages visits over recent months and depends on sufficient observations. It cannot recover visits during the camera week. No permission for automated extraction was established. [Google’s metric definition](https://support.google.com/business/answer/6263531?hl=en)
- **Longdo traffic map — VERIFIED data provenance, UNVERIFIED archive.** Longdo identifies iTIC as the traffic provider. No public, reusable segment-speed history for 25–31 August was verified. Current traffic colours cannot be aligned to August frames. [Longdo terms and sources](https://map.longdo.com/terms/)
- **Grab / Bolt fare estimators — UNVERIFIED historical access.** A present-day quote for a chosen origin, destination and vehicle class cannot reconstruct August fares or reveal how many passengers requested rides.
- **DDproperty / Hipflat — UNVERIFIED historical access and reuse.** Current asking prices would depend on the units listed and duplicated today. No reproducible August listing snapshot or licensed collection route was established.
- **BMA Check ผังเมือง land-use viewer — VERIFIED failed link.** The city’s linked browser endpoint returned HTTP 404 from Windows. This finding applies to that URL only. [BMA e-service directory](https://webportal.bangkok.go.th/public/cpud/page/sub/30506) · [Tested endpoint](https://cityplangis.bangkok.go.th/bma_cpudd/cmpweb)

## Dashboard hypothesis

The magnitude of the near-minus-far difference in mean daylight, dry taxi share will shrink when near and far cameras are compared within similar densities of hotels, hospitals and shopping centres. Show camera counts on both sides of each density band, keep equal camera weights and retain site-cluster bootstrap intervals.
