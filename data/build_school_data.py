"""
build_school_data.py: pull every College Scorecard row for the schools in our
ranking lists into ONE file.

INPUT
    - The hand-typed ranking lists in this folder: top50programs.py,
      top50csprograms.py, top50businessprograms.py, top5coopschools.py
    - The raw Scorecard download in DS2500/raw_data_files/ (the MERGED*_PP.csv files)

OUTPUT
    data/scorecard_schools.csv  (~38 MB)
        Every year's row for every school in the lists, stacked into one table.
        Open it with:
            pd.read_csv("scorecard_schools.csv", dtype=str, keep_default_na=False)

    The rows are copied exactly as they are in the raw files: all columns,
    original text, including "NA" (no data) and "PS" (privacy suppressed).
    The only addition is a YEAR column (first column) saying which file the row
    came from: YEAR 2014 = MERGED2014_15_PP.csv.

HOW SCHOOLS ARE FOUND
    1. Each name in the lists is looked up in the newest MERGED file. If it is
       spelled differently there, NAME_FIXES gives the Scorecard spelling.
    2. That gives the school's UNITID, which is used to pull its row from every
       year. (The Scorecard uses each school's current name in every year's file,
       so the name and UNITID always point to the same school.)
    3. Northeastern is hardcoded: every row with OPEID6 002199, which covers all
       three campuses (Boston, Professional Programs, Oakland). Older files show
       "Northeastern University Oakland" for rows that are really Mills College,
       before the 2022 merger. Those rows have a different OPEID6, so they are
       left out.

RUN
    python build_school_data.py      (about 2 minutes)
"""

import os

import pandas as pd

# The hand-typed ranking lists (in this same folder)
from top50programs import top_50_schools
from top50csprograms import top_50_cs_programs
from top50businessprograms import top_50_business_schools
from top5coopschools import top_coop_schools

RANKINGS = [top_50_schools, top_50_cs_programs, top_50_business_schools,
            top_coop_schools]

HERE = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(HERE, "..", "..", "raw_data_files")
OUTPUT = os.path.join(HERE, "scorecard_schools.csv")
NEU_OPEID6 = "002199"

# Names in our lists that are spelled differently in the Scorecard.
# Format: "name in our list": "name in the Scorecard". Each was checked by hand.
NAME_FIXES = {
    "California Institute of Technology (Caltech)": "California Institute of Technology",
    "Columbia University": "Columbia University in the City of New York",
    "Georgia Institute of Technology": "Georgia Institute of Technology-Main Campus",
    "Massachusetts Institute of Technology (MIT)": "Massachusetts Institute of Technology",
    "Miami University (Ohio)": "Miami University-Oxford",
    "New Mexico Tech": "New Mexico Institute of Mining and Technology",
    "New York University (NYU)": "New York University",
    "Penn State": "Pennsylvania State University-Main Campus",
    "Purdue University": "Purdue University-Main Campus",
    "Tulane University": "Tulane University of Louisiana",
    "UMass Amherst": "University of Massachusetts-Amherst",
    "UNC Chapel Hill": "University of North Carolina at Chapel Hill",
    "University of California, Berkeley": "University of California-Berkeley",
    "University of California, Davis": "University of California-Davis",
    "University of California, Irvine": "University of California-Irvine",
    "University of California, Los Angeles (UCLA)": "University of California-Los Angeles",
    "University of California, San Diego": "University of California-San Diego",
    "University of Cincinnati": "University of Cincinnati-Main Campus",
    "University of Maryland–College Park": "University of Maryland-College Park",
    "University of Michigan": "University of Michigan-Ann Arbor",
    "University of Michigan–Ann Arbor": "University of Michigan-Ann Arbor",
    "University of Minnesota": "University of Minnesota-Twin Cities",
    "University of Pittsburgh": "University of Pittsburgh-Pittsburgh Campus",
    "University of Southern California (USC)": "University of Southern California",
    "University of Tennessee": "The University of Tennessee-Knoxville",
    "University of Texas at Austin": "The University of Texas at Austin",
    "University of Virginia": "University of Virginia-Main Campus",
    "University of Washington": "University of Washington-Seattle Campus",
    "University of Wisconsin–Madison": "University of Wisconsin-Madison",
    "Virginia Tech": "Virginia Polytechnic Institute and State University",
    "Washington University in St. Louis": "Washington University in St Louis",
}


def load_school_names():
    """Return every school name that appears in any of the ranking lists
    (each list is a dict of school name -> rank)."""
    names = set()
    for ranking in RANKINGS:
        names.update(ranking.keys())
    return names


def find_unitids(names, newest_file):
    """Look up each list name in the newest raw file and return its UNITID.
    Stops with an error if a name is missing or appears more than once, so a
    school is never silently skipped or mixed up with another."""
    schools = pd.read_csv(newest_file, dtype=str, keep_default_na=False,
                          usecols=["UNITID", "INSTNM"])
    unitids = {}
    problems = []
    for name in sorted(names):
        scorecard_name = NAME_FIXES.get(name, name)
        found = schools[schools["INSTNM"] == scorecard_name]
        if len(found) == 1:
            unitids[name] = found["UNITID"].iloc[0]
        else:
            problems.append(f"  {name!r}: {len(found)} Scorecard schools named "
                            f"{scorecard_name!r}")
    if problems:
        raise SystemExit("Fix these names in NAME_FIXES:\n" + "\n".join(problems))
    return unitids


def main():
    merged_files = sorted(f for f in os.listdir(RAW_DIR)
                          if f.startswith("MERGED") and f.endswith("_PP.csv"))
    names = load_school_names()
    unitids = find_unitids(names, os.path.join(RAW_DIR, merged_files[-1]))
    print(f"{len(names)} names in the lists -> {len(set(unitids.values()))} schools")

    frames = []
    for filename in merged_files:
        raw = pd.read_csv(os.path.join(RAW_DIR, filename), dtype=str,
                          keep_default_na=False, low_memory=False)
        keep = raw["UNITID"].isin(unitids.values()) | (raw["OPEID6"] == NEU_OPEID6)
        rows = raw[keep].copy()
        rows.insert(0, "YEAR", filename[6:10])       # "MERGED2014_15..." -> "2014"
        frames.append(rows)
        print(f"  {filename}: {len(rows)} rows")

    # Columns that only exist in some years are left blank in the others
    combined = pd.concat(frames, ignore_index=True).fillna("")
    combined.to_csv(OUTPUT, index=False)
    print(f"Wrote {os.path.basename(OUTPUT)}: {len(combined)} rows x "
          f"{len(combined.columns)} columns, {os.path.getsize(OUTPUT) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
