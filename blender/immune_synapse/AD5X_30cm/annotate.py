import sys, os
from PIL import Image, ImageDraw, ImageFont
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
f_t, f_b, f_r, f_s = ImageFont.truetype(B, 40), ImageFont.truetype(B, 24), ImageFont.truetype(R, 22), ImageFont.truetype(R, 19)
PARTS = [
    (1, "Base - left half", "A1", "Black"), (2, "Base - right half", "A2", "Black"), (3, "Base dowel pins x2", "A1", "Black"),
    (4, "Plaque", "B", "Gold + Black"), (5, "Short posts x2", "G", "Silver"), (6, "Gold rings + post caps", "B", "Gold"),
    (7, "Rods, lower parts x2", "G", "Silver"), (8, "Rod couplers x2", "B", "Gold"),
    (9, "Macrophage core (inside, smooth)", "C", "Pink/Purple/Orange"), (10, "Macrophage shell - lower", "D1", "Lilac"),
    (11, "Macrophage shell - upper", "D2", "Lilac"), (12, "MHC class II", "F", "Green"), (13, "Antigenic peptide", "F", "Orange"),
    (14, "B7 (CD80/CD86)", "G", "Turquoise"), (15, "T cell core (inside)", "E1", "Mandarin/Brown/Red"), (16, "TCR", "F", "Blue"),
    (17, "CD4", "F", "Red"), (18, "CD28", "G", "Yellow"), (19, "Rods, upper parts x2", "G", "Silver"),
    (20, "Gold entry sleeves x2", "B", "Gold"), (21, "Labels x7", "B", "Gold + Black"), (22, "Label clips x5", "B", "Gold"),
    (23, "Leader wires x7", "G", "Bronze or 1.5 mm brass wire"),
    (24, "T cell shell - lower", "E2", "Pumpkin"), (25, "T cell shell - upper", "E2", "Pumpkin"),
]
COL = {"Black": (25, 25, 25), "Gold": (228, 189, 104), "Silver": (166, 169, 170), "Lilac": (174, 150, 212), "Green": (0, 174, 66),
       "Orange": (255, 106, 19), "Turquoise": (0, 177, 183), "Pumpkin": (255, 144, 22), "Blue": (10, 41, 137), "Red": (193, 46, 31),
       "Yellow": (244, 238, 42), "Bronze": (132, 125, 72), "Mandarin": (249, 153, 99)}
STEPS = {
    1: ("STEP 1 - Base", ["Push the 2 dowel pins (3) into the left half (1),", "slide the right half (2) on and glue the seam.",
                          "Glue the plaque (4) into the front recess."]),
    2: ("STEP 2 - Posts and lower rods", ["Gold rings (6) over the holes, then press in the", "2 short posts (5) and the 2 lower rods (7).",
                                          "Put a coupler (8) on top of each lower rod."]),
    3: ("STEP 3 - Macrophage", ["Set the core (9) into the lower shell (10), close it with",
                                 "the upper shell (11) and glue the seam (0.25 mm gap).",
                                 "Set the cell on the posts."]),
    4: ("STEP 4 - Macrophage receptors", ["Press MHC-II (12) and B7 (14) into the holes on top", "of the macrophage; put the peptide (13) between",
                                          "the two MHC chains (dot of glue)."]),
    5: ("STEP 5 - Helper T cell", ["Set the core (15) into the lower shell (24), close it with the upper shell (25), glue the seam.",
                                   "Press TCR (16), CD4 (17), CD28 (18) into the bottom. Slide the gold sleeves (20) and",
                                   "the upper rods (19) into its sides, then lower it into the couplers (8)."]),
    6: ("STEP 6 - Labels", ["Snap the label clips (22) on the rods and glue the", "labels (21) on them. Bend the leader wires (23)",
                            "from each label to its part."]),
}


def frame(im, title, lines):
    W, H = im.size
    out = Image.new("RGB", (W, H + 170), (236, 236, 232))
    out.paste(im, (0, 170))
    d = ImageDraw.Draw(out)
    d.rectangle((0, 0, W, 165), fill=(30, 45, 110))
    lines = [ln for ln in lines]
    d.text((40, 22), title, font=f_t, fill=(255, 255, 255))
    for i, ln in enumerate(lines):
        d.text((42, 78 + i * 28), ln, font=f_r, fill=(225, 230, 255))
    return out


for fn in sorted(os.listdir(src)):
    if not fn.endswith(".png"):
        continue
    im = Image.open(os.path.join(src, fn)).convert("RGB")
    if fn.startswith("00_"):
        W, H = im.size
        out = Image.new("RGB", (W + 620, H + 110), (236, 236, 232))
        out.paste(im, (0, 110))
        d = ImageDraw.Draw(out)
        d.rectangle((0, 0, W + 620, 100), fill=(30, 45, 110))
        d.text((40, 26), "Helper T cell - Macrophage synapse  |  30 cm  |  Flashforge AD5X parts", font=f_t, fill=(255, 255, 255))
        x0 = W + 20
        d.text((x0, 130), "No.  Part                      Plate  Colour", font=f_b, fill=(30, 45, 110))
        for i, (num, name, plate, colour) in enumerate(PARTS):
            y = 175 + i * 44
            d.ellipse((x0, y - 2, x0 + 34, y + 32), fill=(30, 45, 110))
            d.text((x0 + 17, y + 15), str(num), font=f_b, fill=(255, 255, 255), anchor="mm")
            d.text((x0 + 46, y + 3), name, font=f_r, fill=(20, 20, 20))
            d.text((x0 + 380, y + 3), plate, font=f_b, fill=(30, 45, 110))
            first = colour.split("/")[0].split(" ")[0]
            if first in COL:
                d.rectangle((x0 + 425, y + 5, x0 + 447, y + 27), fill=COL[first], outline=(60, 60, 60))
            d.text((x0 + 455, y + 5), colour if len(colour) < 18 else colour[:17] + ".", font=f_s, fill=(40, 40, 40))
        out.save(os.path.join(dst, "00_exploded_overview_parts.png"))
    elif "_step_" in fn:
        st = int(fn.split("_step_")[1].split(".")[0])
        frame(im, *STEPS[st]).save(os.path.join(dst, fn))
    elif fn.startswith("07_"):
        frame(im, "FINISHED - height 30 cm", ["All 25 parts assembled. Base 34 x 19 cm."]).save(os.path.join(dst, fn))
print("annotated")
