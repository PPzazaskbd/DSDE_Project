# Brief: brainstorm extra data sources for the taxi thesis

You are one of 7 independent agents. Each has a different angle (given in your task). Work alone; don't read the other agents' output files.

## Project
University data-science project (Chula CEDT, course 2110403 DSDE), due Sun 6 Dec 2026. Today is Wed 2 Dec 2026.
Main data: 100 Bangkok BMA traffic cameras, ~61k still images, **Tue 25 – Mon 31 Aug 2026**, one frame every ~10 min, ~06:00–21:00 local time (Asia/Bangkok).
Camera metadata, with lat/lon: `E:\CEDT\4_Y2T1\DSDE\DSDE_project\data\bronze\cctv_info.csv`.

**Read `E:\CEDT\4_Y2T1\DSDE\DSDE_project\THESIS.md` first.** Thesis: do CCTV locations near a BTS/MRT station show a different taxi share (taxis ÷ taxis + other passenger cars) than locations far from one?

## Course requirement this feeds
The course requires collecting extra data by scraping or APIs. Either:
- at least **3 simple sources** (HTTP, API, HTML), or
- **1 interactive source** that needs Playwright, Selenium or Crawlee.

Extra sources that make the analysis more insightful earn more points. Sources get joined in a DuckDB pipeline by camera location (lat/lon, distance, buffer), by time (hour within 25–31 Aug 2026), or both.

## What a good source does for this thesis
- **Explains or tests the near-vs-far difference.** Examples: taxi demand generators near stations, competing modes (buses, motorbike taxis, ride-hailing), station ridership, rail station entrances or exits.
- **Controls a confounder.** Examples: road type or lanes, land use, CBD-ness, weather (rain changes taxi demand), traffic speed.
- **Has data for 25–31 Aug 2026** if it's time-varying. A static source (locations, attributes) only needs to be current.
- **Is actually reachable from a Windows laptop in Thailand** without paid keys. Free keys are OK if signup is instant.

## Your job
1. Brainstorm candidate sources from your angle. Aim for 5–10 real candidates, not 30 vague ones.
2. **Verify the top candidates live**: actually call the endpoint or fetch the page (curl, Python requests, or web fetch). Record the real URL, the response shape (a few fields or rows), whether auth or a key is needed, rate limits, and whether historical data covers 25–31 Aug 2026. Mark each claim **VERIFIED** (you saw it) or **UNVERIFIED** (from memory or docs).
3. Write your result to the output file named in your task, as Markdown:
   - **Top 3 picks**, each with: name, URL or endpoint, simple or interactive, auth, coverage, join key (spatial, temporal or both), what it does for the thesis in one sentence, how hard to collect (S/M/L), risks, and a tiny example of the response.
   - **Other candidates**: one line each, with verified/unverified status.
   - **Rejected**: one line each, with the reason (dead, paywalled, no history, irrelevant).
   - **One analysis idea** your top source enables, as a one-sentence hypothesis the dashboard could show.

## Rules
- Don't edit any file except your own output file. Don't install packages globally. Don't write pipeline code.
- Don't scrape aggressively: at most a handful of requests per site.
- Be honest about what you could not verify.
- Keep the output file under ~150 lines.
