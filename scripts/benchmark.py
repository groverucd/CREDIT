"""Load tests POST /score with many visitors at once.

Start the server with the rate limit raised (SCORE_LIMIT_PER_MINUTE=1000000), then:
    python scripts/benchmark.py --url http://127.0.0.1:8000 --users 20 --requests 4000
"""
import argparse
import asyncio
import statistics
import time

import httpx

APPLICANT = {
    "monthly_income": 5000, "monthly_debt": 900, "loan_amount": 12000, "term_months": 36,
    "sub_grade": "C2", "revol_util": 45, "delinq_2yrs": 0, "inquiries_6mo": 1,
    "open_accounts": 7, "public_records": 0, "employment_years": 4,
    "ever_delinquent": False, "major_derogatory": False,
    "home_ownership": "RENT", "purpose": "debt_consolidation",
}


async def visitor(client, count, times):
    for _ in range(count):
        start = time.perf_counter()
        response = await client.post("/score", json=APPLICANT)
        times.append((time.perf_counter() - start) * 1000)
        response.raise_for_status()
        assert response.json()["id"] is not None, "decision was not saved"


async def main(args):
    async with httpx.AsyncClient(base_url=args.url, timeout=30) as client:
        await visitor(client, 50, [])  # warm up
        times: list[float] = []
        start = time.perf_counter()
        await asyncio.gather(*(
            visitor(client, args.requests // args.users, times) for _ in range(args.users)))
        seconds = time.perf_counter() - start
    cuts = statistics.quantiles(times, n=100)
    print(f"{len(times)} requests, {args.users} at once: {len(times) / seconds:.0f} per second, "
          f"p50 {cuts[49]:.1f} ms, p95 {cuts[94]:.1f} ms, p99 {cuts[98]:.1f} ms, 0 errors")


parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--users", type=int, default=20)
parser.add_argument("--requests", type=int, default=4000)
asyncio.run(main(parser.parse_args()))
