"""Render the four-stage V-Idiom Neuro-Symbolic method diagram (method only, no app I/O)."""

from pathlib import Path

from PIL import Image, ImageDraw

from generate_flowchart import (
    draw_arrow_down,
    draw_card_with_header,
    draw_diamond,
    draw_pill_label,
    load_font,
)

OUT_PATH = Path(__file__).resolve().parent / "diagrams" / "v_idiom_method_4_stages.png"


def draw_stage_tag(draw, x, y, text, color):
    f = load_font(24, bold=True)
    tb = draw.textbbox((0, 0), text, font=f)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    r = max(tw, th) / 2 + 18
    draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
    draw.text((x - tw / 2, y - th / 2 - 3), text, font=f, fill="#ffffff")


def main():
    W, H = 2500, 2960
    img = Image.new("RGB", (W, H), "#ffffff")
    draw = ImageDraw.Draw(img)
    cx = W // 2

    f_main = load_font(42, bold=True)
    f_sub = load_font(25)
    title = "V-IDIOM NEURO-SYMBOLIC: FOUR-STAGE METHOD"
    sub = "Ontology-anchored graded cross-lingual idiom equivalence (Vietnamese \u2013 English)"
    tb = draw.textbbox((0, 0), title, font=f_main)
    draw.text((cx - (tb[2] - tb[0]) / 2, 50), title, font=f_main, fill="#0f172a")
    sb = draw.textbbox((0, 0), sub, font=f_sub)
    draw.text((cx - (sb[2] - sb[0]) / 2, 112), sub, font=f_sub, fill="#64748b")

    # Idiom representation (shared by query q and candidate c)
    rep_box = (cx - 820, 180, cx + 820, 380)
    draw_card_with_header(
        draw,
        box=rep_box,
        header_text="IDIOM REPRESENTATION (QUERY q, CANDIDATE c)",
        bullets=[
            "Figurative gloss  +  four-axis conceptual frame F = (Context, Action, Result, Purpose)",
            "Axis values drawn from a controlled criteria inventory (236 criteria)",
        ],
        border_color="#64748b",
        header_bg="#cbd5e1",
        body_bg="#f8fafc",
        title_color="#334155",
    )
    draw_arrow_down(draw, cx, 380, 440)

    # Stage (i): Ontology frame matching
    s1 = (cx - 820, 440, cx + 820, 720)
    draw_card_with_header(
        draw,
        box=s1,
        header_text="ONTOLOGY FRAME MATCHING  \u2192  S_onto",
        bullets=[
            "Axis-by-axis comparison of F(q) and F(c), equal axis weights",
            "Identical criterion: 1.0   |   Related criterion (same axis, similarity \u2265 0.70): 0.75   |   Otherwise: 0",
            "S_onto = (sum of axis scores) / (number of active axes)",
        ],
        border_color="#d97706",
        header_bg="#fde68a",
        body_bg="#fffbeb",
        title_color="#b45309",
    )
    draw_stage_tag(draw, s1[0], s1[1], "i", "#d97706")
    draw_arrow_down(draw, cx, 720, 780)

    # Decision: identical frame
    d1_cy, d1_rx, d1_ry = 885, 420, 105
    draw_diamond(
        draw, cx, d1_cy, d1_rx, d1_ry,
        fill="#dcfce7", outline="#16a34a",
        title="IDENTICAL FRAME?",
        subtitle="(S_onto = 1.0 on all non-empty axes)",
        title_color="#14532d", sub_color="#166534",
    )

    fast_x = 200
    draw.line([(cx - d1_rx, d1_cy), (fast_x, d1_cy)], fill="#16a34a", width=6)
    draw_pill_label(draw, (cx - d1_rx + fast_x) / 2 + 30, d1_cy - 32, "YES: HARD FRAME MATCH", "#16a34a", "#15803d")

    draw_arrow_down(draw, cx, d1_cy + d1_ry, 1080, color="#0284c7")
    draw_pill_label(draw, cx + 140, d1_cy + d1_ry + 38, "NO (S_onto < 1.0)", "#0284c7", "#0369a1")

    # Stage (ii): Frame-anchored embedding
    s2 = (cx - 820, 1080, cx + 820, 1360)
    draw_card_with_header(
        draw,
        box=s2,
        header_text="FRAME-ANCHORED EMBEDDING  \u2192  S_Transformer, S_Gloss",
        bullets=[
            "Concatenate frame labels and gloss:  \"[Context | Action | Result | Purpose] : Gloss\"",
            "Encode with BGE-M3 into 1024-d L2-normalised vectors",
            "S_Transformer = cos([Frame] : Gloss)      S_Gloss = cos(Gloss only)",
        ],
        border_color="#0284c7",
        header_bg="#bae6fd",
        body_bg="#f0f9ff",
        title_color="#0369a1",
    )
    draw_stage_tag(draw, s2[0], s2[1], "ii", "#0284c7")
    draw_arrow_down(draw, cx, 1360, 1420)

    # Stage (iii): Hybrid scoring
    s3 = (cx - 820, 1420, cx + 820, 1620)
    draw_card_with_header(
        draw,
        box=s3,
        header_text="HYBRID SCORING  \u2192  S_hybrid",
        bullets=[
            "S_hybrid = 0.5 \u00b7 S_Transformer  +  0.5 \u00b7 S_onto      (equal neural / symbolic weights)",
        ],
        border_color="#7c3aed",
        header_bg="#ddd6fe",
        body_bg="#f5f3ff",
        title_color="#5b21b6",
    )
    draw_stage_tag(draw, s3[0], s3[1], "iii", "#7c3aed")
    draw_arrow_down(draw, cx, 1620, 1680)

    # Stage (iv): Tiered equivalence assignment
    d2_cy, d2_rx, d2_ry = 1800, 470, 115
    draw_diamond(
        draw, cx, d2_cy, d2_rx, d2_ry,
        fill="#ffedd5", outline="#d97706",
        title="TIERED EQUIVALENCE ASSIGNMENT",
        subtitle="(S_hybrid, S_onto, semantic floor S_Gloss \u2265 0.60)",
    )
    draw_stage_tag(draw, cx - d2_rx - 10, d2_cy - 70, "iv", "#d97706")

    out_y1, out_y2 = 2160, 2560
    b_left = (80, out_y1, 820, out_y2)
    b_mid = (880, out_y1, 1620, out_y2)
    b_right = (1680, out_y1, 2420, out_y2)

    # Hard-match fast track into Exact tier
    draw.line([(fast_x, d1_cy), (fast_x, out_y1 - 14)], fill="#16a34a", width=6)
    draw.polygon([(fast_x, out_y1), (fast_x - 12, out_y1 - 20), (fast_x + 12, out_y1 - 20)], fill="#16a34a")
    draw_pill_label(draw, fast_x + 10, 1250, "S_hybrid = 1.0", "#16a34a", "#15803d", fill="#f0fdf4")

    left_in_x = 560
    draw.line([(cx - d2_rx, d2_cy), (left_in_x, d2_cy)], fill="#16a34a", width=5)
    draw_arrow_down(draw, left_in_x, d2_cy, out_y1, color="#16a34a")
    draw_pill_label(draw, left_in_x, d2_cy + 150, "S_hybrid \u2265 0.80 & S_onto \u2265 0.75", "#16a34a", "#15803d")

    draw_arrow_down(draw, cx, d2_cy + d2_ry, out_y1, color="#0284c7")
    draw_pill_label(draw, cx, d2_cy + d2_ry + 105, "S_hybrid \u2265 0.62 & S_onto \u2265 0.50", "#0284c7", "#0369a1")

    right_in_x = 2050
    draw.line([(cx + d2_rx, d2_cy), (right_in_x, d2_cy)], fill="#dc2626", width=5)
    draw_arrow_down(draw, right_in_x, d2_cy, out_y1, color="#dc2626")
    draw_pill_label(draw, right_in_x, d2_cy + 150, "Otherwise, or S_Gloss < 0.60", "#dc2626", "#b91c1c")

    draw_card_with_header(
        draw, box=b_left,
        header_text="EXACT EQUIVALENT",
        bullets=[
            "Hard frame match: S_onto = 1.0",
            "or S_hybrid \u2265 0.80",
            "and S_onto \u2265 0.75",
            "and S_Gloss \u2265 0.60",
        ],
        border_color="#16a34a", header_bg="#bbf7d0", body_bg="#f0fdf4", title_color="#15803d",
    )
    draw_card_with_header(
        draw, box=b_mid,
        header_text="NEAR EQUIVALENT",
        bullets=[
            "0.62 \u2264 S_hybrid < 0.80",
            "and S_onto \u2265 0.50",
            "and S_Gloss \u2265 0.60",
            "(partial or related-criterion frame overlap)",
        ],
        border_color="#0284c7", header_bg="#bae6fd", body_bg="#f0f9ff", title_color="#0369a1",
    )
    draw_card_with_header(
        draw, box=b_right,
        header_text="NON-EQUIVALENT",
        bullets=[
            "False frame match:",
            "S_hybrid \u2265 0.80 but S_Gloss < 0.60",
            "or S_onto < 0.50",
            "or S_hybrid < 0.62",
        ],
        border_color="#dc2626", header_bg="#fecaca", body_bg="#fef2f2", title_color="#b91c1c",
    )

    # Legend
    f_leg = load_font(21)
    legend = (
        "Stages: (i) ontology frame matching  \u2022  (ii) frame-anchored embedding  "
        "\u2022  (iii) hybrid scoring  \u2022  (iv) tiered equivalence assignment"
    )
    lb = draw.textbbox((0, 0), legend, font=f_leg)
    draw.text((cx - (lb[2] - lb[0]) / 2, 2640), legend, font=f_leg, fill="#475569")
    note = "Candidates within each tier are ranked by S_hybrid; Exact Equivalents precede Near Equivalents."
    nb = draw.textbbox((0, 0), note, font=f_leg)
    draw.text((cx - (nb[2] - nb[0]) / 2, 2685), note, font=f_leg, fill="#475569")

    img = img.crop((0, 0, W, 2760))
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PATH, format="PNG")
    print("Saved:", OUT_PATH)


if __name__ == "__main__":
    main()
