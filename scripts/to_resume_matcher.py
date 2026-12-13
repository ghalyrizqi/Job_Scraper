#!/usr/bin/env python3
"""Copy scraped jobs into a local Resume Matcher checkout's jobs/ folder.

Each job becomes one Markdown file that Resume Matcher's coding-agent flow
picks up ("Tailor my resume for every job in jobs/"). Jobs already exported,
including ones Resume Matcher has moved to jobs/done/, are skipped.

Jobs are ranked by how many of your skills their description mentions, so
--limit takes the best overlaps first. Standard library only.

Examples:
  python scripts/to_resume_matcher.py --list                 # preview, write nothing
  python scripts/to_resume_matcher.py --limit 5              # top 5 London/UK jobs
  python scripts/to_resume_matcher.py --location . --limit 3 # any location
  python scripts/to_resume_matcher.py --url https://uk.indeed.com/viewjob?jk=...
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT.parent / "resume-matcher" / "jobs"

# Tools and platforms from the resume; matched as whole words in descriptions.
DEFAULT_SKILLS = [
    "airflow", "dbt", "bigquery", "gcp", "google cloud", "gcs", "aws", "redshift", "s3",
    "lambda", "kubernetes", "docker", "spark", "scala", "python", "sql", "postgresql",
    "postgres", "mysql", "clickhouse", "duckdb", "mongodb", "trino", "jenkins", "ci/cd",
    "elementary", "grafana", "tableau", "airbyte", "dlt", "etl", "elt", "data warehouse",
    "data modeling", "data modelling",
]


def skill_hits(text: str, skills: list[str]) -> list[str]:
    low = text.lower()
    return [s for s in skills if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", low)]


def slug(s: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n].strip("-") or "x"


def job_key(job: dict) -> str:
    m = re.search(r"(?:jk=|/view/|/jobs/)([A-Za-z0-9_-]{6,})", job.get("url", ""))
    return slug(m.group(1) if m else job.get("url", ""), 24)


def to_markdown(job: dict) -> str:
    meta = [
        ("Company", job.get("company")), ("Role", job.get("title")),
        ("Location", job.get("location")), ("Work arrangement", job.get("work_arrangement")),
        ("Salary", job.get("salary")), ("Posted", job.get("date_posted")),
        ("Source", job.get("ats")), ("Apply", job.get("direct_url") or job.get("url")),
    ]
    lines = [f"# {job.get('title', '')} at {job.get('company', '')}", ""]
    lines += [f"- **{k}:** {v}" for k, v in meta if v]
    lines += ["", "## Job description", "", (job.get("description") or "").strip(), ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs-file", default=str(ROOT / "output" / "all_jobs.json"))
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="Resume Matcher jobs/ folder")
    ap.add_argument("--location", default=r"london|united kingdom|\buk\b|england",
                    help="regex on the location (case-insensitive); '.' for any")
    ap.add_argument("--title", default="", help="optional regex on the job title")
    ap.add_argument("--days", type=int, default=14, help="only jobs first seen in the last N days")
    ap.add_argument("--min-hits", type=int, default=2, help="minimum skill mentions")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--url", action="append", default=[], help="export these job URLs only")
    ap.add_argument("--list", action="store_true", help="print the ranking, write nothing")
    args = ap.parse_args()

    jobs = json.loads(Path(args.jobs_file).read_text(encoding="utf-8")).get("jobs", [])
    out = Path(args.out)
    existing = {p.name for p in out.glob("*.md")} | {p.name for p in (out / "done").glob("*.md")}
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    loc_re = re.compile(args.location, re.I)
    title_re = re.compile(args.title, re.I) if args.title else None

    ranked = []
    for job in jobs:
        desc = job.get("description") or ""
        if args.url:
            if job.get("url") not in args.url and job.get("direct_url") not in args.url:
                continue
        else:
            if len(desc) < 300 or not loc_re.search(job.get("location") or ""):
                continue
            if title_re and not title_re.search(job.get("title") or ""):
                continue
            seen = job.get("first_seen") or ""
            try:
                if seen and datetime.fromisoformat(seen.replace("Z", "+00:00")) < cutoff:
                    continue
            except ValueError:
                pass
        hits = skill_hits(desc, DEFAULT_SKILLS)
        if not args.url and len(hits) < args.min_hits:
            continue
        name = f"{slug(job.get('company', ''), 30)}--{slug(job.get('title', ''))}--{job_key(job)}.md"
        ranked.append((len(hits), name, job, hits))

    ranked.sort(key=lambda r: -r[0])
    picked = [r for r in ranked if r[1] not in existing][: args.limit]

    for n, name, job, hits in picked:
        print(f"{n:2d} skills  {job.get('title', '')[:45]:45}  {job.get('company', '')[:25]:25}  {job.get('location', '')[:28]}")
        print(f"           {', '.join(hits)}")
    print(f"\n{len(ranked)} matching job(s), {len(ranked) - len([r for r in ranked if r[1] not in existing])} already exported, {len(picked)} selected.")

    if args.list or not picked:
        return
    out.mkdir(parents=True, exist_ok=True)
    for _, name, job, _ in picked:
        (out / name).write_text(to_markdown(job), encoding="utf-8")
    print(f"Wrote {len(picked)} file(s) to {out}")
    print('Next: open Claude Code in the resume-matcher folder and ask "Tailor my resume for every job in jobs/".')


if __name__ == "__main__":
    main()
