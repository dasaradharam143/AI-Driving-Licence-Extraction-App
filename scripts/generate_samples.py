from __future__ import annotations

from pathlib import Path
import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont


SAMPLES_DIR = Path(__file__).resolve().parent.parent / "backend" / "samples"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)


def generate_uk_pdf_sample(out_path: Path) -> None:
    """Create a realistic synthetic 2-page UK-style driving licence PDF (Front & Back)."""
    doc = fitz.open()

    # --- Page 1: Front of Driving Licence ---
    page1 = doc.new_page(width=620, height=390)
    # Soft card background
    page1.draw_rect(fitz.Rect(15, 15, 605, 375), color=(0.75, 0.80, 0.88), fill=(0.96, 0.97, 0.99), width=1.5, radius=0.04)
    # Top banner
    page1.draw_rect(fitz.Rect(15, 15, 605, 68), color=(0.12, 0.25, 0.52), fill=(0.12, 0.25, 0.52))
    page1.draw_rect(fitz.Rect(28, 26, 66, 56), color=(1, 1, 1), fill=(0.08, 0.18, 0.42), width=1.2)
    page1.insert_text((36, 46), "UK", fontsize=14, fontname="helv", color=(1, 1, 1))
    page1.insert_text((80, 42), "DRIVING LICENCE", fontsize=17, fontname="helv", color=(1, 1, 1))
    page1.insert_text((80, 58), "UNITED KINGDOM  |  SYNTHETIC SAMPLE DOCUMENT", fontsize=8.5, fontname="helv", color=(0.82, 0.89, 1.0))

    # Photo placeholder box
    page1.draw_rect(fitz.Rect(34, 90, 165, 252), color=(0.68, 0.74, 0.82), fill=(0.89, 0.92, 0.96), width=1)
    page1.draw_circle(fitz.Point(99, 145), 24, color=(0.50, 0.58, 0.68), fill=(0.76, 0.81, 0.88))
    page1.draw_rect(fitz.Rect(64, 178, 134, 232), color=(0.50, 0.58, 0.68), fill=(0.76, 0.81, 0.88), radius=0.2)
    page1.insert_text((62, 246), "HOLDER PHOTO", fontsize=7.5, fontname="helv", color=(0.35, 0.42, 0.52))

    # Signature box
    page1.draw_rect(fitz.Rect(34, 268, 165, 315), color=(0.78, 0.82, 0.88), fill=(1, 1, 1), width=0.8)
    page1.insert_text((44, 297), "E. M. Thornton", fontsize=13, fontname="tiro", color=(0.15, 0.20, 0.30))
    page1.insert_text((36, 327), "7. Holder's Signature", fontsize=7.5, fontname="helv", color=(0.40, 0.45, 0.55))

    # Structured fields on right
    fields = [
        ("1. Surname:", "THORNTON", 98),
        ("2. Given Names:", "ELEANOR MAY", 124),
        ("3. Date of Birth:", "14/08/1992", 150),
        ("4a. Date of Issue:", "22/05/2021", 176),
        ("4b. Date of Expiry:", "21/05/2031", 202),
        ("4c. Issuing Authority:", "DVLA SWANSEA", 228),
        ("5. Licence Number:", "THORN908142EM9AB", 254),
        ("8. Address:", "42 OAKWOOD CRESCENT, BRISTOL, BS8 4PL", 280),
        ("9. Categories:", "AM / A / B1 / B", 306),
    ]
    for label, value, y in fields:
        page1.insert_text((186, y), label, fontsize=9.5, fontname="helv", color=(0.32, 0.38, 0.48))
        page1.insert_text((312, y), value, fontsize=10.5, fontname="helv", color=(0.08, 0.11, 0.18))

    page1.insert_text((186, 354), "Page 1 of 2 — Front of Driving Licence", fontsize=8, fontname="helv", color=(0.45, 0.50, 0.58))

    # --- Page 2: Back of Driving Licence ---
    page2 = doc.new_page(width=620, height=390)
    page2.draw_rect(fitz.Rect(15, 15, 605, 375), color=(0.75, 0.80, 0.88), fill=(0.97, 0.98, 1.0), width=1.5, radius=0.04)
    page2.draw_rect(fitz.Rect(15, 15, 605, 58), color=(0.12, 0.25, 0.52), fill=(0.12, 0.25, 0.52))
    page2.insert_text((32, 42), "ENTITLEMENTS, VEHICLE CATEGORIES & CONDITIONS (BACK)", fontsize=12.5, fontname="helv", color=(1, 1, 1))

    # Table header
    page2.draw_rect(fitz.Rect(34, 78, 586, 102), color=(0.82, 0.86, 0.92), fill=(0.90, 0.93, 0.97))
    headers = [("9. Category", 44), ("Description", 122), ("10. Valid From", 305), ("11. Valid To", 400), ("12. Codes", 495)]
    for h_text, hx in headers:
        page2.insert_text((hx, 94), h_text, fontsize=9, fontname="helv", color=(0.15, 0.22, 0.35))

    rows = [
        ("AM", "Mopeds (up to 50cc)", "22/05/2021", "21/05/2031", "-"),
        ("A", "Motorcycles (Tricycles only)", "19/06/2022", "21/05/2031", "79(3)"),
        ("B1", "Motor tricycles / quadricycles", "22/05/2021", "21/05/2031", "-"),
        ("B", "Motor cars up to 3,500 kg", "22/05/2021", "21/05/2031", "01"),
    ]
    y_pos = 122
    for cat, desc, vf, vt, code in rows:
        page2.draw_line(fitz.Point(34, y_pos + 8), fitz.Point(586, y_pos + 8), color=(0.88, 0.90, 0.94), width=0.6)
        page2.insert_text((44, y_pos), cat, fontsize=9.5, fontname="helv", color=(0.08, 0.12, 0.20))
        page2.insert_text((122, y_pos), desc, fontsize=9.5, fontname="helv", color=(0.18, 0.22, 0.30))
        page2.insert_text((305, y_pos), vf, fontsize=9.5, fontname="helv", color=(0.18, 0.22, 0.30))
        page2.insert_text((400, y_pos), vt, fontsize=9.5, fontname="helv", color=(0.18, 0.22, 0.30))
        page2.insert_text((495, y_pos), code, fontsize=9.5, fontname="helv", color=(0.18, 0.22, 0.30))
        y_pos += 26

    # Additional details on back
    page2.draw_rect(fitz.Rect(34, 240, 586, 336), color=(0.82, 0.86, 0.92), fill=(0.95, 0.97, 0.99), width=0.8)
    page2.insert_text((44, 260), "12. Information Codes / Restrictions: 01 - Eyesight correction (glasses/lenses required); 79(3) - Restricted to tricycles", fontsize=8.8, fontname="helv", color=(0.12, 0.16, 0.24))
    page2.insert_text((44, 284), "Organ Donor: YES", fontsize=9.2, fontname="helv", color=(0.12, 0.16, 0.24))
    page2.insert_text((44, 306), "Document Discriminator: UK-DL-2021-88419", fontsize=9.2, fontname="helv", color=(0.12, 0.16, 0.24))
    page2.insert_text((44, 326), "Notes: Holder must carry corrective lenses while operating Category B vehicles.", fontsize=8.5, fontname="helv", color=(0.30, 0.36, 0.45))

    page2.insert_text((34, 358), "Page 2 of 2 — Back of Driving Licence", fontsize=8, fontname="helv", color=(0.45, 0.50, 0.58))

    doc.save(str(out_path))
    doc.close()


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def generate_india_png_sample(out_path: Path) -> None:
    """Create a realistic synthetic Indian Union Driving Licence PNG scan."""
    w, h = 1120, 700
    img = Image.new("RGB", (w, h), color=(244, 247, 252))
    draw = ImageDraw.Draw(img)

    # Card frame & subtle security pattern
    draw.rounded_rectangle([24, 24, w - 24, h - 24], radius=24, fill=(250, 252, 255), outline=(170, 185, 208), width=3)
    draw.rectangle([24, 24, w - 24, 126], fill=(22, 62, 118))
    # Tricolor accent bar
    draw.rectangle([24, 126, w - 24, 134], fill=(238, 128, 36))
    draw.rectangle([24, 134, w - 24, 141], fill=(255, 255, 255))
    draw.rectangle([24, 141, w - 24, 149], fill=(25, 135, 84))

    f_title = _load_font(30, bold=True)
    f_sub = _load_font(19, bold=False)
    f_label = _load_font(20, bold=True)
    f_val = _load_font(22, bold=False)
    f_small = _load_font(16, bold=False)

    draw.text((54, 42), "INDIAN UNION DRIVING LICENCE", fill=(255, 255, 255), font=f_title)
    draw.text((54, 84), "STATE OF KARNATAKA — TRANSPORT DEPARTMENT (SYNTHETIC SAMPLE)", fill=(214, 228, 250), font=f_sub)

    # Smart card chip graphic
    draw.rounded_rectangle([54, 175, 134, 232], radius=8, fill=(219, 186, 98), outline=(165, 132, 52), width=2)
    draw.line([54, 203, 134, 203], fill=(165, 132, 52), width=2)
    draw.line([94, 175, 94, 232], fill=(165, 132, 52), width=2)

    # Photo box on right
    draw.rectangle([850, 175, 1060, 445], fill=(226, 234, 245), outline=(148, 165, 190), width=2)
    draw.ellipse([905, 215, 1005, 315], fill=(168, 182, 202))
    draw.rounded_rectangle([880, 325, 1030, 425], radius=24, fill=(168, 182, 202))
    draw.text((896, 456), "Holder Signature: A. V. Rao", fill=(60, 75, 95), font=f_small)

    entries = [
        ("DL No:", "KA03 20190048172", 180),
        ("Name:", "ARJUN VIKRAM RAO", 232),
        ("S/D/W of:", "VIKRAM RAO", 276),
        ("DOB:", "03-11-1994", 320),
        ("Blood Group:", "O+", 364),
        ("Date of Issue:", "18-07-2019", 408),
        ("Valid Till (NT):", "17-07-2039", 452),
        ("Class of Vehicle:", "MCWG, LMV", 496),
        ("Issuing Authority:", "RTO BENGALURU EAST (KA03)", 540),
        ("Address:", "184, 12TH MAIN ROAD, INDIRANAGAR, BENGALURU 560038", 584),
        ("Organ Donor:", "YES", 628),
    ]

    for lbl, val, y in entries:
        x_lbl = 165 if y < 230 else 54
        x_val = 270 if y < 230 else 255
        draw.text((x_lbl, y), lbl, fill=(68, 82, 105), font=f_label)
        draw.text((x_val, y), val, fill=(18, 25, 38), font=f_val)

    img.save(str(out_path), format="PNG")


if __name__ == "__main__":
    generate_uk_pdf_sample(SAMPLES_DIR / "sample_uk_driving_licence.pdf")
    generate_india_png_sample(SAMPLES_DIR / "sample_india_dl_card.png")
    print(f"Generated sample documents in {SAMPLES_DIR}")
