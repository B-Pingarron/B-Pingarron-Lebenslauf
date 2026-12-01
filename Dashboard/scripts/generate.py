#!/usr/bin/env python3
"""
Generates the dashboard CV's computed artefacts from data/career.json.

Two outputs:

  src/generated/timeline_chart.html   the career timeline, with {{timeline_role_N_*}}
                                      placeholders left intact so build.js can localise it

  src/generated/values.json           numbers that must never be typed by hand

The timeline geometry was not invented here — it was reverse-engineered from the
hand-authored template and verified against all nine existing roles:

    left  = 24 + (year - 2013) * 48 + (month - 1) * 4      # 4px per month, 48px per year
    width = (months - 1) * 4

The donut percentages are computed by merging role intervals, so overlapping roles
(Hefner over The Butcher, DataCraft over AI & Data) are never double-counted.

Run:  python scripts/generate.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAREER = ROOT / "data" / "career.json"
GENERATED = ROOT / "src" / "generated"

# --- timeline geometry, reverse-engineered and verified ----------------------------------
YEAR_ZERO = 2013
PX_PER_YEAR = 48
PX_PER_MONTH = 4
LEFT_PAD = 24
STEM_HEIGHT = 45
AXIS_YEARS = range(2013, 2028)  # 24px .. 696px, the original 15 ticks

COLORS = {"gold": "#B8922A", "crimson": "#7D1A1A", "forest": "#2D5016"}
ROW_CLASS = {0: "top", 1: "bottom"}


def month_index(ym: str) -> int:
    year, month = (int(p) for p in ym.split("-"))
    return year * 12 + (month - 1)


def span_months(start: str, end: str | None) -> int:
    if end is None:
        raise ValueError(f"open-ended interval cannot be measured: {start}")
    return month_index(end) - month_index(start) + 1


def left_px(ym: str) -> int:
    year, month = (int(p) for p in ym.split("-"))
    return LEFT_PAD + (year - YEAR_ZERO) * PX_PER_YEAR + (month - 1) * PX_PER_MONTH


def width_px(start: str, end: str) -> int:
    return (span_months(start, end) - 1) * PX_PER_MONTH


def merged_months(intervals: list[tuple[int, int]]) -> int:
    """Union length of [start, end] month-index intervals. Overlaps count once."""
    if not intervals:
        return 0
    intervals = sorted(intervals)
    total, cur_start, cur_end = 0, intervals[0][0], intervals[0][1]
    for start, end in intervals[1:]:
        if start <= cur_end + 1:
            cur_end = max(cur_end, end)
        else:
            total += cur_end - cur_start + 1
            cur_start, cur_end = start, end
    return total + cur_end - cur_start + 1


# --- timeline -----------------------------------------------------------------------------
def render_years() -> str:
    return "\n".join(
        f'    <div class="timeline-tick" style="left:{LEFT_PAD + (y - YEAR_ZERO) * PX_PER_YEAR}px;">'
        f'</div><div class="timeline-year" style="left:{LEFT_PAD + (y - YEAR_ZERO) * PX_PER_YEAR}px;">'
        f"{y}</div>"
        for y in AXIS_YEARS
    )


def render_role(role: dict) -> str:
    color = COLORS[role["color"]]
    n = role["tl"]
    name = "{{timeline_role_%d_name}}" % n
    sub = "{{timeline_role_%d_sub}}" % n
    row = ROW_CLASS[role["row"]]

    labels = (
        f'<div class="tl-labels"><div class="tl-label-name" style="color:{color};">{name}</div>'
        f'<div class="tl-label-sub">{sub}</div></div>'
    )
    bar = f'<div class="tl-bar" style="width:{width_px(role["start"], role["end"])}px;background:{color};"></div>'
    dot = f'<div class="tl-dot" style="background:{color};"></div>'
    stem = f'<div class="tl-stem" style="height:{STEM_HEIGHT}px;background:{color};"></div>'

    inner = f"{labels}{bar}{dot}{stem}" if row == "top" else f"{stem}{dot}{bar}{labels}"
    return (
        f'    <div class="timeline-role {row}" style="left:{left_px(role["start"])}px;color:{color};">\n'
        f"      {inner}\n"
        f"    </div>"
    )


def write_timeline(roles: list[dict]) -> None:
    parts = [
        '<div class="timeline-axis"></div>',
        "    <!-- Year markers and ticks — strict 48px gap, 4px/month -->",
        render_years(),
        "    <!-- Month markers: 1px line every 4px -->",
        '    <div style="position:absolute;left:24px;right:24px;top:50%;height:1px;'
        "width:calc(100% - 48px);background:repeating-linear-gradient(90deg, "
        "var(--light-gray) 0px, var(--light-gray) 1px, transparent 1px, transparent 4px);"
        'pointer-events:none;z-index:1;transform:translateY(-50%);"></div>',
        "",
    ]
    for role in roles:
        months = span_months(role["start"], role["end"])
        parts.append(f'    <!-- {role["id"]} — {role["start"]}→{role["end"]}, {months}mo -->')
        parts.append(render_role(role))
        parts.append("")
    (GENERATED / "timeline_chart.html").write_text("\n".join(parts), encoding="utf-8")


# --- pip band ----------------------------------------------------------------------------
def write_pip_band(groups: list[dict]) -> None:
    """Emits the tool-set pip band as a fragment, so the numbers cannot drift from career.json."""
    halves = []
    for gi, group in enumerate(groups, start=1):
        cls = group["pip_class"]
        cols = []
        for ii, item in enumerate(group["items"], start=1):
            n = int(item["value"])
            pips = f'<div class="p {cls}"></div>' * n + '<div class="p"></div>' * (10 - n)
            cols.append(
                f'        <div class="pip-col"><div class="pip-col-name">'
                f'{{{{pip_{gi}_{ii}}}}}</div><div class="pip-2x5">{pips}</div></div>'
            )
        halves.append(
            f'    <div class="pip-half">\n'
            f'      <div class="pip-half-lbl">{{{{pip_{gi}_title}}}}</div>\n'
            f'      <div class="pip-cols">\n'
            + "\n".join(cols)
            + "\n      </div>\n    </div>"
        )
    fragment = '\n    <div class="pip-half-sep"></div>\n'.join(halves)
    (GENERATED / "pip_band.html").write_text(fragment + "\n", encoding="utf-8")


# --- projects matrix ----------------------------------------------------------------------
def write_matrix(career: dict) -> None:
    """Small multiples: the same stage frame repeated once per project, so the three projects
    become comparable at a glance. Two row sets: 4 (the pipeline proper) and 5 (with the source).
    A cell is filled when the project actually has that stage; the coverage row counts them."""
    projects = sorted(career["projects"], key=lambda p: p["rank"])
    sets = {
        4: ["erhebung", "modell", "speicher", "darstellung"],
        5: ["quelle", "erhebung", "modell", "speicher", "darstellung"],
    }

    for rows, stages in sets.items():
        parts = ['<div class="mx-corner"></div>']
        for proj in projects:
            parts.append('<div class="mx-head">{{' + proj["name_key"] + '}}</div>')

        for stage in stages:
            parts.append('<div class="mx-stage">{{matrix_stage_' + stage + '}}</div>')
            for proj in projects:
                cell = next(c for c in proj["pipeline"] if c["stage"] == stage)
                if cell["tool"]:
                    parts.append(f'<div class="mx-cell on"><i></i><span>{cell["tool"]}</span></div>')
                else:
                    parts.append('<div class="mx-cell"><i></i></div>')

        parts.append('<div class="mx-stage mx-stage-cov">{{matrix_cov}}</div>')
        for proj in projects:
            have = sum(1 for c in proj["pipeline"] if c["stage"] in stages and c["tool"])
            parts.append(f'<div class="mx-cell mx-cov">{have}/{len(stages)}</div>')

        html = '\n  '.join(parts)
        (GENERATED / f"matrix_{rows}.html").write_text(f'<div class="matrix">\n  {html}\n</div>\n', encoding="utf-8")
        print(f"  matrix_{rows}.html — {len(stages)} stages × {len(projects)} projects")


# --- computed values ----------------------------------------------------------------------
def compute_values(roles: list[dict]) -> dict[str, str]:
    def months_for(domain: str) -> int:
        return merged_months(
            [
                (month_index(r["start"]), month_index(r["end"]))
                for r in roles
                if r.get("domain") == domain and r.get("end")
            ]
        )

    hospo, data = months_for("gastronomy"), months_for("data")
    total = hospo + data
    if not total:
        raise SystemExit("no measurable roles — check the domain field in career.json")

    p_hospo = round(100 * hospo / total)
    p_data = 100 - p_hospo

    return {
        "donut_hospo": str(p_hospo),
        "donut_data": str(p_data),
        "donut_years": str(round(total / 12)),
        "months_hospo": str(hospo),
        "months_data": str(data),
        "months_total": str(total),
    }


def main() -> None:
    career = json.loads(CAREER.read_text(encoding="utf-8"))
    GENERATED.mkdir(parents=True, exist_ok=True)

    roles = [r for r in career["roles"] if r.get("timeline", True) is not False]
    missing = [r["id"] for r in roles if "tl" not in r]
    if missing:
        raise SystemExit(f"roles without a timeline index: {missing}")
    roles.sort(key=lambda r: r["start"])

    write_timeline(roles)
    write_pip_band(career["skills"]["groups"])
    write_matrix(career)
    values = compute_values(career["roles"])
    (GENERATED / "values.json").write_text(
        json.dumps(values, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"timeline_chart.html — {len(roles)} roles")
    for role in roles:
        print(
            f"  {role['id']:14s} left={left_px(role['start']):>3d} "
            f"width={width_px(role['start'], role['end']):>3d} "
            f"{ROW_CLASS[role['row']]:6s} {span_months(role['start'], role['end']):>2d}mo"
        )
    print("values.json —")
    print(
        f"  gastronomy {values['months_hospo']}mo · data {values['months_data']}mo · "
        f"total {values['months_total']}mo ({values['donut_years']}y) "
        f"→ {values['donut_hospo']}% / {values['donut_data']}%"
    )


if __name__ == "__main__":
    main()
