"""Measure the reader on real pages.

    python -m eval.run                 every file in eval/pages
    python -m eval.run --limit 5       a quick look

Put photos in eval/pages. To measure accuracy as well, put a hand-corrected body
next to a photo under the same name (algebra.jpg + algebra.tex).
"""
import argparse
import asyncio
import json
import statistics
import time
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

from tolatex.engines import EngineError, default_engine
from tolatex.latex import clean_model_output, strip_unsure
from tolatex.main import sniff
from tolatex.pipeline import convert
from tolatex.review import meaning, tokenize

HERE = Path(__file__).parent


def tokens(body: str) -> list[str]:
    return [m for t in tokenize(strip_unsure(body)) if (m := meaning(t))]


def match(body: str, reference: str) -> float:
    """1.0 means nothing to correct. Ignores spacing and equivalent spellings such as x^{3} and x^3."""
    return SequenceMatcher(None, tokens(body), tokens(clean_model_output(reference)), autojunk=False).ratio()


async def one(engine, page: Path, out: Path, slots: asyncio.Semaphore) -> dict:
    async with slots:
        start = time.monotonic()
        row = {"page": page.name}
        data = page.read_bytes()
        try:
            c = await convert(engine, data, sniff(data))
        except EngineError as e:
            return row | {"status": "not read", "detail": str(e)}
        row["seconds"] = round(time.monotonic() - start, 1)
    out.joinpath(page.name + ".tex").write_text(c.body, encoding="utf-8")
    status = "no sandbox" if c.result is None else "compiled" if c.result.pdf else "failed"
    row |= {"status": status, "repairs": c.repairs, "unsure": c.body.count(r"\unsure{")}
    if c.result and c.result.error:
        row["detail"] = c.result.error.message
    reference = page.with_suffix(".tex")
    if reference.exists():
        row["match"] = round(match(c.body, reference.read_text(encoding="utf-8")), 3)
    return row


async def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--pages", type=Path, default=HERE / "pages")
    args.add_argument("--limit", type=int)
    args.add_argument("--parallel", type=int, default=3)
    a = args.parse_args()

    files = sorted(p for p in a.pages.glob("*") if p.is_file() and sniff(p.read_bytes()[:16]))[: a.limit]
    if not files:
        raise SystemExit(f"No JPG, PNG, WebP or PDF files in {a.pages}")
    out = HERE / "results" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    engine, slots, rows = default_engine(), asyncio.Semaphore(a.parallel), []
    for done in asyncio.as_completed([one(engine, f, out, slots) for f in files]):
        row = await done
        rows.append(row)
        print("  ".join(f"{k}={v}" for k, v in row.items()), flush=True)
        # Rewritten after each page, so stopping early loses nothing.
        out.joinpath("results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")

    n = len(rows)
    ok = [r for r in rows if r["status"] == "compiled"]
    print(f"\n{n} pages: {len(ok)} compiled ({len(ok) / n:.0%}), {sum(r['repairs'] == 0 for r in ok)} first time")
    if missing := [r for r in rows if r["status"] in ("not read", "no sandbox")]:
        print(f"{len(missing)} could not be tested (reading service or sandbox), so the rate above is too low")
    if scores := [r["match"] for r in rows if "match" in r]:
        print(f"Match with corrected pages: median {statistics.median(scores):.1%}, worst {min(scores):.1%} ({len(scores)} pages)")
    print(f"Saved in {out}")


if __name__ == "__main__":
    asyncio.run(main())
