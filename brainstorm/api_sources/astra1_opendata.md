# Bangkok civic data for the station-distance comparison

The district polygons are ready to use. A point-in-polygon check against the project CSV placed **all 100 cameras in exactly one district each, across 19 districts**. Traffy adds reports from the actual capture week. BMA motorcycle-taxi inventories provide a competing-mode measure. One verified Thawi Watthana stand lies 154 m from camera 529.

## Top 3 picks

### 1. Bangkok district polygons — VERIFIED download and camera join

- **Access and effort.** Simple HTTP GET, no key, S. One request returned HTTP 200 and a 412,820-byte GeoJSON FeatureCollection with 50 features in longitude/latitude. The ArcGIS service advertises a 1,000-record response limit. Its request-rate quota is UNVERIFIED. [Download the polygons](https://services1.arcgis.com/jSaRWj2TDlcN1zOC/ArcGIS/rest/services/TH_Bangkok_District/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson)
- **Coverage and example.** Static 2018 geography published by Esri Thailand. Example polygon properties are `District=1001, AMP_NAME=PHRA NAKHON, AMP_NAMT=พระนคร, YEAR=2018`. BMA separately lists 50 districts. Equivalence of every boundary to its August 2026 position is UNVERIFIED. The population fields describe 2018. [Layer provenance](https://www.arcgis.com/sharing/rest/content/items/bf8fb1873ef548739ae1eebfd3f179d6?f=json) · [BMA administrative reference](https://webportal.bangkok.go.th/ard/page/sub/30989/)
- **Spatial join and use.** Assign a four-digit district code to each camera. Districts 1030, 1002 and 1001 contain 16, 13 and 11 cameras respectively. Show the near and far camera counts per district before interpreting a citywide difference. A within-district sensitivity comparison is feasible only where both groups occur. Preserve equal camera weighting and the thesis's site-cluster uncertainty method.

### 2. Traffy Fondue public Bangkok complaint search — VERIFIED week-level response

- **Access and effort.** Simple JSON GET, no key, M. A bounded Windows request returned HTTP 200, `status=true`, `total=7247` and three sample records. That total covers all issues matched by the date query. The request-rate quota and completeness of pagination are UNVERIFIED. [Reproduce the three-record query](https://publicapi.traffy.in.th/share/teamchadchart/search?start=2026-08-25&end=2026-08-31&limit=3)
- **Coverage and example.** Ticket `2026-82NCNL` returned `timestamp=2026-08-31 16:53:54.919549+00`, `coords=["100.50196","13.75344"]` and `type=null`. Other fields include `description`, `state`, `last_activity` and `problem_type_abdul`. The example converts to 23:53 Bangkok time, outside the camera hours. Extending the query end to 1 September returned actual 1 September tickets.
- **Spatial and temporal join.** Parse coordinates as longitude then latitude, deduplicate by ticket ID, convert submission timestamps to Asia/Bangkok, and count relevant reports within 500 m by local date. Compare the near–far result with camera-days near reported obstructions or flooding removed. Reporting time can lag the incident, so exact frame-level attribution is unsupported.
- **Risk.** Taxi-refusal cases and usable traffic-report counts near cameras during eligible hours are UNVERIFIED. A trial `type=จราจร` query yielded zero records and the sampled records had empty classifications. Validate Thai description matches manually before publishing a count. A lack of reports cannot establish normal traffic or the absence of refusals.

### 3. BMA district motorcycle-taxi stands — VERIFIED Bang Khae and Thawi Watthana workbooks, partial study coverage

- **Access and effort.** Simple BMA CKAN search plus direct XLSX download, no key, S for one district or M to reconcile multiple workbooks. The Bang Khae file returned HTTP 200 and 23,618 bytes. Request-rate quota is UNVERIFIED. [BMA catalog search](https://data.bangkok.go.th/api/3/action/package_search?q=วินจักรยานยนต์) · [Bang Khae XLSX](https://data.bangkok.go.th/dataset/f6b4fd5d-da5b-4c80-b6a6-9a12c3b9d4ec/resource/0f4aa639-fabc-479e-b40d-42734a5afb25/download/11-1040.xlsx)
- **Coverage and example.** The first two worksheet rows contain codes and Thai field descriptions. A real stand row contains `WIN_ID=1040001, WIN_NAME=ตลาดสดบางแค(แสงฟ้า), NUM_DRIVER=24, DCODE=1040, lat=13.7114059, lng=100.4239039`. The file is a static inventory. Operation and staffing on 25–31 August are UNVERIFIED.
- **Spatial join and use.** In a district with verified inventory coverage, count distinct stand IDs within 500 m of a camera to describe access to motorcycle taxis near rail stations. Check adjacent-district inventories before treating a camera's buffer as complete. Registered drivers measure stand capacity rather than hourly presence.
- **Risk.** Bang Khae (1040) and Prawet (1032) contain zero study cameras. Thawi Watthana (1048) contains two cameras. Its XLSX returned HTTP 200 and supplied 35 rows with numeric coordinate pairs. A haversine check across all 100 cameras found one coordinate row within 500 m of camera 529 (154 m) and none within 500 m of any other camera. The closest stand to camera 1188 was 846 m. Completeness of the district inventory is UNVERIFIED. Mark uncollected districts as missing. [Prawet entry](https://data.bangkok.go.th/dataset/prw0018) · [Thawi Watthana XLSX](https://data.bangkok.go.th/dataset/28f705f1-6cd9-4f06-8106-cd8dceb5ae94/resource/2748c4a2-d385-4d27-80ff-fd8cb308a385/download/11-1048-1.xlsx)

## Other candidates

- **VERIFIED — DLT registered fleet by province, vehicle class and fuel.** National CKAN and the DLT publisher listed one 28 February 2026 snapshot. The anonymous 697,734-byte CSV includes Bangkok, class รย. 6 (passenger hire car up to seven persons), and four vehicles in the CNG/diesel cell. Aggregate across fuel types for fleet context. August stock is UNVERIFIED and a Bangkok-wide total supplies no camera-level variation. [National CKAN metadata](https://data.go.th/api/3/action/package_show?id=dataset_1_1_04) · [DLT CSV](https://gdcatalog.dlt.go.th/dataset/e8b7d87e-5a3c-4b8b-854c-974d3b600256/resource/e5a037c6-3cc2-415e-b559-e6e85cfba2ca/download/stt_car_fuel_at_25690228.csv)
- **VERIFIED — QSNCC historical event calendar.** The venue lists Nippon Haku Bangkok in Exhibition Halls 5–6 on 28–30 August, 10:00–20:00. Use a local-date/hour indicator only for cameras demonstrably near the venue or its MRT access. Camera overlap and visitor numbers are UNVERIFIED. [Venue event record](https://www.qsncc.com/en/whats-on/event-calendar/nippon-haku-bangkok-2026/)
- **VERIFIED — Thai public-holiday calendar.** The MFA's domestic public-holiday list gives 12 August as the August holiday, with no entry during 25–31 August. Use ordinary weekday/weekend labels for this comparison. A holiday indicator has no variation during the study week. [MFA calendar, printed page 460](https://image.mfa.go.th/mfa/0/mkKfL2iULZ/March_2026/March_2026.pdf#page=460)

## Rejected for the capture-week analysis

- **VERIFIED — Traffy Exchange bulk CSV.** Its developer reference requires a bearer token for the v2 issue download. The public Bangkok search above already returned dated, geolocated records anonymously. [Exchange documentation](https://exchange.traffy.in.th/docs.html)
- **VERIFIED — BMA Red Line passenger statistics.** The catalog surfaced a Light Red Line CSV for Buddhist years 2564–2566 (2021–2023). That resource ends before the study week and covers a different rail service from the thesis's BTS/MRT exposure. [BMA dataset](https://data.bangkok.go.th/dataset/srtetpassenger)

## Dashboard hypothesis

Among districts containing both near and far cameras, the average within-district difference in daylight, dry taxi share will be smaller in magnitude than the citywide near–far difference if district composition explains part of the observed association.
