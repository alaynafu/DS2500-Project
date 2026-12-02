"""
Parse a saved copy of a U.S. News "Best Undergraduate ... Programs" rankings
page (Business, Computer Science, ...) and write the top-N schools to a CSV.

The page is saved by hand from a browser (File > Save Page As), because
U.S. News blocks automated requests. Click "Load More" until the schools you
need are showing before saving: the page only includes what was loaded.

Usage:
    python scrape_usnews_rankings.py "<saved page>.html" --out data/top50_business_schools.csv
    python scrape_usnews_rankings.py "<saved page>.html" --out data/top50_cs_schools.csv [--top 50]
"""

import argparse
import csv
import html
import json
import re


def strip_tags(fragment):
    """Return the visible text lines of an HTML fragment."""
    fragment = re.sub(r"<script.*?</script>|<style.*?</style>", "", fragment, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", fragment))
    return [line.strip() for line in text.split("\n") if line.strip()]


def to_number(value):
    """'$73,978' -> 73978, '4.8' -> 4.8, missing -> None."""
    if value is None:
        return None
    cleaned = re.sub(r"[^\d.]", "", str(value))
    if not cleaned:
        return None
    return float(cleaned) if "." in cleaned else int(cleaned)


def parse_cards(page):
    """Parse every school card in the page's markup (includes 'Load More' schools)."""
    page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    starts = list(re.finditer(
        r'<div[^>]*detail-card-colleges[^>]*name="([^"]+)"[^>]*id="([^"]*)"', page))
    schools = []
    for n, match in enumerate(starts):
        end = starts[n + 1].start() if n + 1 < len(starts) else len(page)
        lines = strip_tags(page[match.start():end])
        name = html.unescape(match.group(1))
        card_id = match.group(2)
        school = {"usnews_id": card_id if card_id.isdigit() else None, "school": name}

        rank_text = next((l for l in lines if re.fullmatch(r"#\d+", l)), None)
        school["rank"] = int(rank_text[1:]) if rank_text else None
        school["tied"] = "(tie)" in lines

        location = next((l for l in lines if re.fullmatch(r".+, [A-Z]{2}", l)), "")
        school["city"], _, school["state"] = location.rpartition(", ")

        # Tuition: one value for private schools, out-of-state + in-state for public.
        school["tuition_out_of_state"] = school["tuition_in_state"] = None
        for i, line in enumerate(lines[:-1]):
            if line == "Tuition and Fees" and lines[i + 1].startswith("$"):
                amount = to_number(lines[i + 1])
                qualifier = lines[i + 2] if i + 2 < len(lines) else ""
                if qualifier == "(in-state)":
                    school["tuition_in_state"] = amount
                else:
                    school["tuition_out_of_state"] = amount
        if school["tuition_in_state"] is None:  # private: same price for everyone
            school["tuition_in_state"] = school["tuition_out_of_state"]

        school["undergrad_enrollment"] = None
        school["reputation_score"] = None
        for i, line in enumerate(lines[:-1]):
            if line == "Undergraduate Enrollment" and school["undergrad_enrollment"] is None:
                school["undergrad_enrollment"] = to_number(lines[i + 1])
            if line == "Reputation Score" and school["reputation_score"] is None:
                school["reputation_score"] = to_number(lines[i + 1])
        schools.append(school)
    return schools


def parse_embedded(page):
    """Extra fields from the page's embedded data, keyed by school name.

    Only the schools in the first server-rendered batch are embedded, so
    schools added with 'Load More' get blanks for these fields.
    """
    start = page.find('"items":[{"primaryKey"')
    if start == -1:
        return {}
    items, _ = json.JSONDecoder().raw_decode(page[start + len('"items":'):])
    extras = {}
    for item in items:
        inst = item.get("institution", {})
        data = item.get("searchData", {})

        def raw(field):
            return (data.get(field) or {}).get("rawValue")

        extras[inst.get("displayName")] = {
            "usnews_id": str(inst.get("primaryKey")),
            "ipeds_unitid": inst.get("xwalkId"),
            "control": inst.get("institutionalControl"),
            "acceptance_rate_pct": raw("acceptanceRate"),
            "avg_hs_gpa": raw("hsGpaAvg"),
            "avg_cost_after_aid": raw("costAfterAid"),
            "pct_receiving_aid": raw("percentReceivingAid"),
        }
    return extras


COLUMNS = [
    "rank", "tied", "school", "city", "state", "control",
    "tuition_out_of_state", "tuition_in_state", "undergrad_enrollment",
    "reputation_score", "acceptance_rate_pct", "avg_hs_gpa",
    "avg_cost_after_aid", "pct_receiving_aid", "ipeds_unitid", "usnews_id",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[1])
    parser.add_argument("html_file")
    parser.add_argument("--top", type=int, default=50,
                        help="keep schools ranked this or better (ties included)")
    parser.add_argument("--out", required=True, help="CSV path to write")
    args = parser.parse_args()

    with open(args.html_file, encoding="utf-8", errors="replace") as f:
        page = f.read()

    schools = parse_cards(page)
    extras = parse_embedded(page)
    for school in schools:
        school.update(extras.get(school["school"], {}))

    top = [s for s in schools if s["rank"] is not None and s["rank"] <= args.top]
    top.sort(key=lambda s: (s["rank"], s["school"]))

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(top)

    lowest = max((s["rank"] for s in schools if s["rank"]), default=None)
    print(f"Parsed {len(schools)} schools (lowest rank on page: #{lowest}).")
    print(f"Wrote {len(top)} schools ranked #{args.top} or better to {args.out}.")
    if lowest is None or lowest < args.top:
        print(f"WARNING: the saved page stops at #{lowest}. Click 'Load More' until "
              f"#{args.top} shows, re-save the page, and run this again.")


if __name__ == "__main__":
    main()
