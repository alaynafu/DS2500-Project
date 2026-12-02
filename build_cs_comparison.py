"""
Cross-check College Factual's top 50 computer science schools against the
U.S. News CS ranks in the saved U.S. News page, and add Northeastern.

Inputs
  data/sources/collegefactual_cs_top50.csv   College Factual "2027 Best Computer
                                             Science Schools", ranks 1-50
  <saved U.S. News CS page>.html             the 90 school cards on the page

Outputs
  data/sources/usnews_cs_saved_page_ranks.csv   every U.S. News school on the page
                                                and where its rank came from
  data/cs_top50_comparison.csv                  College Factual top 50 + Northeastern

Usage:
    python build_cs_comparison.py "<saved U.S. News CS page>.html"
"""

import csv
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("usn", HERE / "scrape_usnews_rankings.py")
usn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(usn)

CF_FILE = HERE / "data/sources/collegefactual_cs_top50.csv"
USN_FILE = HERE / "data/sources/usnews_cs_saved_page_ranks.csv"
OUT_FILE = HERE / "data/cs_top50_comparison.csv"

# Northeastern is not in College Factual's CS list or the saved U.S. News page.
# These figures come from its College Factual page, which ranks the broader
# "Computer & Information Sciences" field, not the narrower CS list.
NEU_URL = ("https://www.collegefactual.com/colleges/northeastern-university/"
           "academic-life/academic-majors/computer-information-sciences/")
NEU_ROW = {
    "cf_cs_rank": "",
    "school": "Northeastern University",
    "city_state": "Boston, MA",
    "usnews_cs_rank": "",
    "usnews_rank_source": "not on saved page (alphabetical list stops at C)",
    "rank_gap_cf_minus_usnews": "",
    "note": ("Not in College Factual's CS top 75. On its College Factual page, "
             "Computer & Information Sciences: #56 of 1,782 nationally (all levels), "
             "#50 nationally for bachelor's; 963 bachelor's degrees; "
             "median grad salary $155,368."),
    "source_url": NEU_URL,
}


def normalize(name):
    """Make College Factual and U.S. News spellings of a name comparable."""
    n = name.lower().replace("&amp;", "and").replace("&", "and")
    n = re.sub(r"--|[,.\-]", " ", n)
    n = re.sub(r"\b(the|at|main campus|seattle campus)\b", " ", n)
    return " ".join(n.split())


def usnews_ranks(page):
    """U.S. News CS rank for every card: the rank badge for the top 10, and
    the "ranked No. X in Computer Science" sentence in each card's free
    description for the alphabetical cards that carry no badge."""
    page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    starts = list(re.finditer(r'<div[^>]*detail-card-colleges[^>]*name="([^"]+)"', page))
    rows = []
    for n, match in enumerate(starts):
        end = starts[n + 1].start() if n + 1 < len(starts) else len(page)
        lines = usn.strip_tags(page[match.start():end])
        badge = next((l for l in lines if re.fullmatch(r"#\d+", l)), None)
        blurb = re.search(r"ranked No\. (\d+) in Computer Science", " ".join(lines))
        if badge:
            rank, source = int(badge[1:]), "rank badge (top 10)"
        elif blurb:
            rank, source = int(blurb.group(1)), "card description"
        else:
            rank, source = None, "not stated on card"
        rows.append({"school": usn.html.unescape(match.group(1)),
                     "usnews_cs_rank": rank, "rank_source": source})
    return rows


def main():
    page = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")

    usn_rows = usnews_ranks(page)
    with open(USN_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["school", "usnews_cs_rank", "rank_source"])
        writer.writeheader()
        writer.writerows(usn_rows)
    by_name = {normalize(r["school"]): r for r in usn_rows}

    with open(CF_FILE, encoding="utf-8") as f:
        cf_rows = list(csv.DictReader(f))

    out = []
    for cf in cf_rows:
        match = by_name.get(normalize(cf["school"]))
        rank = match["usnews_cs_rank"] if match else None
        out.append({
            "cf_cs_rank": int(cf["cf_rank"]),
            "school": cf["school"],
            "city_state": cf["city_state"],
            "usnews_cs_rank": rank if rank is not None else "",
            "usnews_rank_source": (match["rank_source"] if match
                                   else "not on saved page"),
            "rank_gap_cf_minus_usnews": (int(cf["cf_rank"]) - rank) if rank else "",
            "note": "",
            "source_url": cf["source_url"],
        })
    out.append(NEU_ROW)

    with open(OUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(NEU_ROW))
        writer.writeheader()
        writer.writerows(out)

    matched = [r for r in out if r["usnews_cs_rank"] != ""]
    print(f"U.S. News schools on saved page: {len(usn_rows)} -> {USN_FILE.relative_to(HERE)}")
    print(f"College Factual top 50 matched to a U.S. News rank: {len(matched)}")
    print(f"Wrote {len(out)} rows (50 + Northeastern) -> {OUT_FILE.relative_to(HERE)}")


if __name__ == "__main__":
    main()
