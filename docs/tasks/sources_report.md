# Bangkok CCTV source and context results

Study window 25–31 August 2026. All joins use local Bangkok time. Frame counts match the image inventory for every camera.

| Silver table | Rows |
|---|---:|
| `rail_stops` | 191 |
| `transit_stops` | 4,287 |
| `rail_frequency` | 9,360 |
| `rain_gauges` | 127 |
| `camera_gauge` | 200 |
| `rain_5min` | 90,720 |
| `places` | 170,286 |
| `camera_places` | 100 |
| `camera_roads` | 100 |
| `camera_context` | 100 |
| `frame_context` | 61,319 |

| Rail definition | Near | Middle | Far |
|---|---:|---:|---:|
| Ten lines | 36 | 24 | 40 |
| BTS/MRT only | 35 | 24 | 41 |
| Exclude ARL and Gold | 33 | 26 | 41 |

- BMA supplied 315 daily pages for 45 distinct gauges. The pages omit 0 expected five-minute timestamps.
- As a separate missing-data check, a full-day query for gauge 27 on 2 December 2026 returned an empty HTML table body. That page had zero observations and was excluded from the study. No study gauge-day showed a partial outage, so the display convention for intermittent outages remains unverified.
- The five retained accumulation columns have 0 null readings. Unusable readings and rows older than ten minutes trigger fallback to the second gauge. A frame with neither gauge usable has null rain and dry status.
- Peak trailing-hour rainfall on 29 August from 13:00 through 16:00, primary gauge followed by backup, was camera 177 gauges 10 (14.5 mm), 12 (25 mm) and camera 915 gauges 33 (16 mm), 111 (0 mm).
- Frame dry status was true 55,059 (89.79%), false 6,260 (10.21%), null 0 (0.00%).
- Rain assignment used gauge1 for 61,319 frames.

- The pinned Overture release uses schema v2. Primary category comes from taxonomy.primary with basic_category as fallback. Bronze holds 239,359 places, and 109,759 qualify for camera counts. Place counts are contemporary proxies for August demand.
- 6,735 silver places lacked a category and were counted under other. The following 40 named categories had the most unmapped silver places.
  beauty_salon (3,154), party_and_event_planning (2,647), spa (2,441), automotive_repair (1,927), social_or_community_service (1,102), gym (883), hair_salon (864), barber (720).
  nail_salon (688), religious_organization (601), park (587), tattoo_and_piercing (563), manufacturer (504), community_center (487), automotive_service (481), skin_care_and_makeup (468).
  printing_service (463), auto_detailing (436), community_and_government (432), massage_therapy (394), motorcycle_repair (392), commercial_industrial (360), laundromat (353), industrial_equipment_manufacturer (326).
  veterinarian (308), tire_dealer_and_repair (283), sports_and_recreation (263), jewelry_and_watches_manufacturer (263), animal_or_pet_service (258), stadium_arena (248), outpatient_care_facility (231), library (227).
  building_or_construction_service (224), car_wash (218), attorney_or_law_firm (217), karaoke_venue (207), smoothie_juice_bar (200), post_office (199), military_site (198), physical_therapy (197).

- OSM served all 100 camera boxes directly. The gap between the two differently named roads was at most 15 m for 68 cameras, with IDs 18, 26, 32, 36, 68, 75, 88, 112, 118, 119, 120, 123, 124, 125, 126, 141, 150, 158, 169, 170, 196, 206, 215, 219, 228, 230, 301, 332, 363, 370, 395, 413, 414, 432, 500, 529, 542, 546, 556, 569, 572, 576, 595, 599, 603, 604, 619, 630, 913, 938, 939, 1028, 1039, 1060, 1070, 1071, 1078, 1103, 1112, 1132, 1188, 1195, 1362, 1368, 1408, 1589, 1804, 1815.
- Unnamed ways share an unknown name for the different-name test. Raw lane and speed tags retain their source units and qualifiers.
- The interchange CSV merges 15 pairs. A complex within 500 m contributes all of its lines. Bus routes are distinct across stops. The transit table includes 108 stops with no trip links and zero routes. Hourly frequency sums both directions and averages across weekdays or weekend days using stop arrival offsets and calendar exceptions.
- Verification passed all nine offline source tests and a full cached rerun. Frame context keys match all 61,319 unique image timestamps.
- The four placeholder camera names and one empty source name are null. All distances use unrounded metres.
