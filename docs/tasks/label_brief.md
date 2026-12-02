# Brief: label taxi crops from contact sheets

You are labelling crops of vehicles seen by Bangkok traffic cameras (352×288 CCTV, upscaled). The labels train a taxi classifier for a university project. A human will check a random sample of your labels against their own, so accuracy matters more than speed. Don't guess: use `unsure`.

## This is feasible: label tile by tile
An earlier attempt by another model marked every tile `unsure`. That was wrong. Most tiles are clear at a glance: the bright pink, green-and-yellow and yellow taxis stand out from grey, white, black and silver private cars. Decide each tile on its own. Use `unsure` only for the specific tiles you can't call; it should be a small minority. Work one sheet at a time: open it, write its 24 rows, then move on.

## Inputs
- Sheets: `E:\CEDT\4_Y2T1\DSDE\DSDE_project\data\labels\sheets\sheet_NNN.jpg`. Each sheet has up to 24 tiles in a 6×4 grid, with the tile number printed above each tile at its top-left.
- `data\labels\sheets\index.csv` has columns `sheet, tile, crop_id, batch`. Label only the sheets whose `batch` equals your batch number.
- In each tile, **label the vehicle inside the thin yellow rectangle.** The area around the rectangle is context only; ignore neighbouring vehicles.
- Open each sheet with your image-viewing tool and look at it carefully. Zoom or crop if your tools allow.

## Labels (use exactly these words)
- `taxi`: a Bangkok metered taxi. Common liveries are:
  - two-tone green and yellow
  - all yellow
  - pink or magenta
  - blue
  - red and blue
  - orange
  - purple, or green
  Clues are the bright solid livery colour, a roof sign ("TAXI-METER" box or light), and a sedan shape (usually a Toyota Corolla Altis or Limo, or an MG). A private car can be red, yellow or pink, so a colour alone is weak evidence; look for the roof sign or the two-tone livery. A dark red sedan with no roof sign is usually a private car.
- `car`: any other passenger car, SUV or private pickup that is not a taxi.
- `other`: bus, truck, van or minibus, songthaew (pickup with a covered bench back), tuk-tuk, motorcycle or a construction vehicle.
- `bad`: the rectangle doesn't hold one vehicle. It's empty road, a sign, a barrier or a shadow, a tiny fragment, or several vehicles with no clear main one.
- `unsure`: a vehicle you can't place confidently, for example when it's too blurry or too dark to tell taxi from car.

## Output
Write `E:\CEDT\4_Y2T1\DSDE\DSDE_project\data\labels\ai\batch_<your batch>.csv` with the header `sheet,tile,label,confidence,note`:
- `confidence` is high, medium or low.
- `note` is optional and at most a few words, such as "roof sign visible" or "pink, no sign".
- Write exactly one row for every tile of every sheet in your batch.

Save the file after each sheet, so partial work survives an interruption. Don't edit any other file.

When you finish, reply with: the number of tiles labelled, the count per label, and anything that was systematically hard.
