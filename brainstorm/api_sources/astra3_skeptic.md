# Could the road or neighbourhood explain Bangkok’s near–far taxi difference?

Start with road class and the carriageway the camera actually sees. A rail-side arterial and a distant residential street can have different taxi shares even if passengers never transfer to rail. Zoning tests a second explanation, and the hotel register gives a measurable tourism exposure. All three returned data over keyless HTTP GET from the project’s Windows environment. They are three separate datasets from two publishers, OSM and BMA.

## Top 3 picks

### 1. OpenStreetMap road hierarchy and lanes

- **VERIFIED · simple API · spatial · M.** A small bounding box around camera 137 returned OSM XML with nodes, ways, node references and tags. Way `32007706` has `name:en=Lat Phrao Road`, `highway=primary`, `lanes=3` and `oneway=yes`. No key. The API advertises a maximum bounding-box area of 0.25 square degrees. A requests-per-minute quota and an August-specific road snapshot are **UNVERIFIED**. [Tested map request](https://api.openstreetmap.org/api/0.6/map?bbox=100.5670,13.8090,100.5680,13.8100) · [API capabilities](https://api.openstreetmap.org/api/0.6/capabilities)
- **Join and interpretation.** For the full set, take the Thailand OSM extract once and select road segments near each camera locally. Resolve intersections, flyovers and frontage roads using the camera’s road name, viewing direction and one eligible frame. Preserve ambiguous matches and missing lane tags as unknown. A divided road’s lane count can describe one carriageway. The extract listing is **VERIFIED**. The full download and historical lane configurations are **UNVERIFIED**. [Geofabrik Thailand](https://download.geofabrik.de/asia/thailand.html)
- **Test.** Compare near and far cameras on equivalent road classes first. Record visible lanes and typical vehicle size separately to test whether camera angle or distance makes taxi colours harder to recognise in one group.

### 2. BMA statutory land-use polygons and floor-area ratio

- **VERIFIED · simple ArcGIS REST API · spatial · S–M.** A point query for camera 137 returned `OBJECTID=604`, `LUP_ZONE=ย.๙`, `LUP_FAR=7.0` and a high-density residential designation. The layer describes the 2013 comprehensive plan. No key. The service reports a 1,000-record response limit. A request-rate limit and the legal status of every polygon during August 2026 are **UNVERIFIED**. [Layer metadata](https://cpudgiapp.bangkok.go.th/arcgis/rest/services/GI_Platform/BMAGI_Planing/MapServer/1?f=pjson) · [Camera 137 query](https://cpudgiapp.bangkok.go.th/arcgis/rest/services/GI_Platform/BMAGI_Planing/MapServer/1/query?geometry=100.56754%2C13.8094&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=LUP_ZONE%2CLUP_FAR%2CLUP_DEST&returnGeometry=false&f=json)
- **Test.** Compare within broad commercial and residential designations to see whether station proximity is standing in for central-city land use. At road boundaries, use the composition of a 250 m buffer or flag conflicting point matches. Permitted floor-area ratio measures development capacity. Actual office occupancy, footfall and construction during the camera week remain unknown.

### 3. BMA register of Thai Hotels Association member hotels

- **VERIFIED · simple CSV · spatial · S.** The direct UTF-8 download contains 71 records with coordinates and fields including `hotel_id,name_e,room,lat,lon`. Example: `100101,Nouvo City Hotel,72,13.76281762,100.4993206` (selected fields). No key. One download covers the city register. Quota, operating dates and occupancy during 25–31 August are **UNVERIFIED**. [Catalogue metadata](https://data.go.th/api/3/action/package_show?id=hotels) · [Direct CSV](https://data.bangkok.go.th/dataset/bac2e301-1fdf-493e-b49c-2fc201545b16/resource/d2b08c18-9071-4d5c-ae3d-bd35740a9393/download/hotel.csv)
- **Test.** Recompute the near–far difference after excluding cameras within 500 m of a listed hotel. A quick local distance check found at least one listed hotel within approximately 500 m for **23/100** cameras and within 1 km for **46/100**. Report how many near and far sites survive. Use room totals as a secondary exposure where available. Zero means zero *listed members* in the buffer.

## Other candidates and independent checks

- **VERIFIED — BMA LPG/NGV station points.** The keyless JSON returned a FeatureCollection reporting 238 features. The first is a PTT NGV station on Kamphaeng Phet 2 with projected coordinates. Inspect its CRS before measuring distances. A proximity analysis tests whether refuelling draws taxis onto particular roads. Station operating status in August and taxi visits are **UNVERIFIED**. [Direct GeoJSON](https://data.go.th/dataset/e0067361-1495-4568-b946-5955df4c7f7e/resource/a74ba038-fb85-43c0-b1de-822dbffcf2f0/download/gasstation.json)
- **VERIFIED — BMA August 2026 intersection survey.** The keyless XLSX has coordinates, roads, time bands and passenger-car counts. Nine named sites were surveyed on 25, 26, 27, 28 or 31 August, including Ramkhamhaeng 24 on the 27th. Match date, road and direction for a traffic-volume check. Vehicles passing over hours and vehicles visible in sampled stills have different units. The workbook groups taxis with passenger cars. [August workbook](https://traffic.bangkok.go.th/re_intersection/intersection/2569/Aug2026.xlsx)
- **VERIFIED — DLT registered taxi fleet.** The official report records 78,031 Bangkok urban taxis (รย.6) at 30 September 2023. This is an independent citywide stock benchmark. Active hours, repeat appearances and road choice prevent conversion to a camera-level count. A matching August 2026 Bangkok stock figure is **UNVERIFIED**. [DLT annual report, statistical table](https://www.dlt.go.th/web-upload/1xff0d34e409a13ef56eea54c52a291126/m_document/187/5600/file_download/89d51e91e5e92ce5879c37d933b85aa8.pdf#page=97)
- **Direct validation of the numerator.** Sample daylight, dry frames across near/far, road class and vehicle size. Have a reviewer blinded to station group label every visible passenger vehicle, including uncertain cases. Compare per-group taxi recall and false-positive rates against the detector. None of the verified external sources provides simultaneous taxi-specific counts from these viewpoints.

## Rejected for this comparison

- **VERIFIED access failure — public Overpass instance.** The test GET for roads within 80 m of camera 137 returned HTTP 406. Use the verified OSM map endpoint for spot checks and the listed regional extract for bulk work. [Endpoint tested](https://overpass-api.de/api/interpreter)
- **UNVERIFIED — ride-hailing pickup histories or taxi-garage dispatch logs.** No reachable, keyless source with timestamped pickups at camera scale was established. An airport pickup-zone map alone cannot identify airport-bound vehicles in a still.

## One dashboard hypothesis

If differences in the types of roads filmed explain the apparent taxi-share gap, the absolute near-minus-far difference will shrink when the same eligible cameras are compared within road classes and standardised to a common road-class mix.

Show the unadjusted estimate on that same subset, the number of near and far cameras per class, and any classes excluded for lack of overlap. Keep the thesis’s equal camera weights within each group and class, daylight/dry eligibility and 200 m site-cluster bootstrap. The adjusted comparison is a sensitivity analysis.
