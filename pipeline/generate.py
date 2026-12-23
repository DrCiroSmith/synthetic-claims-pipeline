"""Generate a seeded, synthetic healthcare claims extract.

Writes four CSV files (members, providers, claims, claim_lines) into
<out>/<batch_id>/. Everything is fake. The same seed always gives the same files.

Claim line keys follow one rule: claim_id, line number and adjustment sequence.
  seq 0  original adjudication
  seq 1  reversal of seq 0 (negative amounts, points back to the original key)
  seq 2  corrected replacement after a reversal (only some reversals get one)

A small share of rows is made messy on purpose (exact duplicate lines, stray
whitespace and lower case codes, unknown members, bad NPIs) so the silver
layer has real cleaning work to do.
"""

import argparse
import csv
import datetime as dt
import random
from pathlib import Path

from pipeline.npi import fake_npi

FIRST_NAMES = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Avery", "Quinn",
               "Jamie", "Drew", "Sam", "Robin", "Parker", "Reese", "Rowan", "Blake"]
LAST_NAMES = ["Rivera", "Nguyen", "Smith", "Garcia", "Patel", "Brown", "Lopez", "Kim",
              "Martin", "Silva", "Cohen", "Diaz", "Walker", "Hughes", "Reyes", "Ortiz"]
ZIPS = ["33166", "33172", "33144", "33126", "33130", "33139", "33309", "33401",
        "32801", "33602", "32202", "33901"]
PLANS = [("COMMERCIAL", 0.55), ("MEDICARE", 0.25), ("MEDICAID", 0.20)]
PLAN_SHARE_PAID = {"COMMERCIAL": 0.80, "MEDICARE": 0.80, "MEDICAID": 1.00}
# Relative claim volume per member, so cost per member keeps a realistic order across plans.
# Calibrated to CMS National Health Expenditure Accounts, 2023: spending per enrollee is about
# $15,800 for Medicare ($1,029.8B / 65.1M), $9,500 for Medicaid ($871.7B / 91.7M) and $7,100 for
# private insurance ($1,464.6B / 207.3M). That is 2.24x and 1.35x private. With the paid shares
# above, Medicare needs 2.24x the commercial claim volume and Medicaid 1.08x. Data stays synthetic.
PLAN_UTILIZATION = {"COMMERCIAL": 1.00, "MEDICARE": 2.24, "MEDICAID": 1.08}
SPECIALTIES = ["FAMILY MEDICINE", "INTERNAL MEDICINE", "PEDIATRICS", "CARDIOLOGY",
               "ORTHOPEDICS", "DERMATOLOGY", "RADIOLOGY", "PHYSICAL THERAPY"]
ORG_SPECIALTIES = ["HOSPITAL", "URGENT CARE", "LABORATORY", "IMAGING CENTER"]
# procedure code -> base fee in dollars (made up fee schedule)
PROCEDURES = {"99212": 60, "99213": 95, "99214": 140, "99203": 120, "99204": 180,
              "80053": 25, "85025": 15, "71046": 55, "93000": 40, "97110": 45,
              "36415": 8, "G0438": 175, "J1885": 12, "73610": 50}
DIAGNOSES = ["E11.9", "I10", "J06.9", "M54.50", "Z00.00", "R51.9", "K21.9", "E78.5",
             "F41.1", "J45.909", "M25.561", "N39.0"]
PLACES_OF_SERVICE = [("11", 0.70), ("22", 0.10), ("20", 0.08), ("81", 0.07), ("23", 0.05)]

YEAR_START = dt.date(2025, 1, 1)
YEAR_END = dt.date(2025, 12, 31)


def _weighted(rng, pairs):
    r = rng.random()
    acc = 0.0
    for value, weight in pairs:
        acc += weight
        if r < acc:
            return value
    return pairs[-1][0]


def _rand_date(rng, start, end):
    return start + dt.timedelta(days=rng.randint(0, (end - start).days))


def _month_start(d):
    return d.replace(day=1)


def make_members(rng, n):
    rows = []
    for i in range(1, n + 1):
        start = _month_start(_rand_date(rng, dt.date(2024, 1, 1), dt.date(2025, 9, 1)))
        end = ""
        if rng.random() < 0.15:
            end_date = _rand_date(rng, start + dt.timedelta(days=60), YEAR_END)
            # coverage ends on the last day of a month
            nxt = (end_date.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
            end = (nxt - dt.timedelta(days=1)).isoformat()
        rows.append({
            "member_id": f"M{i:06d}",
            "first_name": rng.choice(FIRST_NAMES),
            "last_name": rng.choice(LAST_NAMES),
            "birth_date": _rand_date(rng, dt.date(1940, 1, 1), dt.date(2023, 12, 31)).isoformat(),
            "sex": rng.choice(["F", "M"]),
            "zip_code": rng.choice(ZIPS),
            "plan_type": _weighted(rng, PLANS),
            "coverage_start": start.isoformat(),
            "coverage_end": end,
        })
    return rows


def make_providers(rng, n):
    rows, seen = [], set()
    while len(rows) < n:
        entity_type = 2 if rng.random() < 0.2 else 1
        npi = fake_npi(rng, entity_type)
        if npi in seen:
            continue
        seen.add(npi)
        if entity_type == 1:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            specialty = rng.choice(SPECIALTIES)
        else:
            name = f"{rng.choice(LAST_NAMES)} {rng.choice(['Health', 'Medical Group', 'Clinic', 'Labs'])}"
            specialty = rng.choice(ORG_SPECIALTIES)
        rows.append({"npi": npi, "provider_name": name, "entity_type": str(entity_type),
                     "specialty": specialty, "state": "FL", "zip_code": rng.choice(ZIPS)})
    return rows


def _bad_npi(npi):
    """Same digits with a wrong check digit."""
    return npi[:9] + str((int(npi[9]) + 1) % 10)


def make_claims(rng, members, providers, n_claims, messy=True):
    claims, lines = [], []
    # Only members covered at some point in the service year can have claims.
    eligible = [m for m in members
                if m["coverage_start"] <= YEAR_END.isoformat()
                and (not m["coverage_end"] or m["coverage_end"] >= YEAR_START.isoformat())]
    cum, total = [], 0.0
    for m in eligible:
        total += PLAN_UTILIZATION[m["plan_type"].strip().upper()]
        cum.append(total)
    for c in range(1, n_claims + 1):
        member = rng.choices(eligible, cum_weights=cum)[0]
        provider = rng.choice(providers)
        cov_start = dt.date.fromisoformat(member["coverage_start"])
        cov_end = dt.date.fromisoformat(member["coverage_end"]) if member["coverage_end"] else YEAR_END
        lo, hi = max(cov_start, YEAR_START), min(cov_end, YEAR_END)
        service_date = _rand_date(rng, lo, hi)
        if messy and rng.random() < 0.005:
            # A service date outside the member's coverage, when the year has room for one.
            if lo > YEAR_START:
                service_date = _rand_date(rng, YEAR_START, lo - dt.timedelta(days=1))
            elif hi < YEAR_END:
                service_date = _rand_date(rng, hi + dt.timedelta(days=1), YEAR_END)
        received = service_date + dt.timedelta(days=rng.randint(1, 30))
        member_id, npi = member["member_id"], provider["npi"]
        if messy and rng.random() < 0.002:
            member_id = f"M9{rng.randint(0, 99999):05d}"  # unknown member
        if messy and rng.random() < 0.002:
            npi = _bad_npi(npi)  # fails the check digit
        claim_id = f"C{c:07d}"
        pos = _weighted(rng, PLACES_OF_SERVICE)
        claims.append({
            "claim_id": claim_id,
            "member_id": member_id,
            "provider_npi": npi,
            "claim_type": "INSTITUTIONAL" if pos in ("21", "22", "23") else "PROFESSIONAL",
            "service_from_date": service_date.isoformat(),
            "service_to_date": service_date.isoformat(),
            "received_date": received.isoformat(),
            "place_of_service": pos,
            "primary_diagnosis": rng.choice(DIAGNOSES),
        })
        share = PLAN_SHARE_PAID[member["plan_type"]]
        for line_no in range(1, rng.choice([1, 1, 2, 2, 3, 4]) + 1):
            code = rng.choice(list(PROCEDURES))
            units = 1 if rng.random() < 0.85 else rng.randint(2, 4)
            fee = PROCEDURES[code] * units
            billed = round(fee * rng.uniform(1.2, 2.0), 2)
            denied = rng.random() < 0.05
            allowed = 0.0 if denied else round(fee * rng.uniform(0.85, 1.0), 2)
            paid = round(allowed * share, 2)
            adjudicated = received + dt.timedelta(days=rng.randint(3, 20))
            base = {"claim_id": claim_id, "line_number": str(line_no), "procedure_code": code,
                    "modifier": "", "units": str(units)}
            original_key = f"{claim_id}-{line_no}-0"
            lines.append({**base, "claim_line_key": original_key, "adjustment_seq": "0",
                          "reverses_claim_line_key": "", "billed_amount": f"{billed:.2f}",
                          "allowed_amount": f"{allowed:.2f}", "paid_amount": f"{paid:.2f}",
                          "line_status": "DENIED" if denied else "PAID",
                          "adjudicated_date": adjudicated.isoformat()})
            if not denied and rng.random() < 0.03:
                rev_date = adjudicated + dt.timedelta(days=rng.randint(5, 40))
                lines.append({**base, "claim_line_key": f"{claim_id}-{line_no}-1", "adjustment_seq": "1",
                              "reverses_claim_line_key": original_key,
                              "billed_amount": f"{-billed:.2f}", "allowed_amount": f"{-allowed:.2f}",
                              "paid_amount": f"{-paid:.2f}", "line_status": "REVERSAL",
                              "adjudicated_date": rev_date.isoformat()})
                if rng.random() < 0.5:
                    new_allowed = round(allowed * rng.uniform(0.7, 1.0), 2)
                    lines.append({**base, "claim_line_key": f"{claim_id}-{line_no}-2", "adjustment_seq": "2",
                                  "reverses_claim_line_key": "", "billed_amount": f"{billed:.2f}",
                                  "allowed_amount": f"{new_allowed:.2f}",
                                  "paid_amount": f"{round(new_allowed * share, 2):.2f}",
                                  "line_status": "PAID",
                                  "adjudicated_date": (rev_date + dt.timedelta(days=1)).isoformat()})
    if messy:
        for row in lines:
            if rng.random() < 0.02:
                row["procedure_code"] = f" {row['procedure_code'].lower()} "
        dupes = [dict(r) for r in lines if rng.random() < 0.005]
        lines.extend(dupes)
    return claims, lines


FILES = {
    "members": ["member_id", "first_name", "last_name", "birth_date", "sex", "zip_code",
                "plan_type", "coverage_start", "coverage_end"],
    "providers": ["npi", "provider_name", "entity_type", "specialty", "state", "zip_code"],
    "claims": ["claim_id", "member_id", "provider_npi", "claim_type", "service_from_date",
               "service_to_date", "received_date", "place_of_service", "primary_diagnosis"],
    "claim_lines": ["claim_line_key", "claim_id", "line_number", "adjustment_seq",
                    "reverses_claim_line_key", "procedure_code", "modifier", "units",
                    "billed_amount", "allowed_amount", "paid_amount", "line_status",
                    "adjudicated_date"],
}


def generate(out_dir, batch_id, seed=42, n_members=2000, n_providers=300, n_claims=20000, messy=True):
    rng = random.Random(seed)
    members = make_members(rng, n_members)
    if messy:
        for row in members:
            if rng.random() < 0.02:
                row["plan_type"] = f" {row['plan_type'].lower()}"
    providers = make_providers(rng, n_providers)
    # Plan type must be clean when it drives paid share, so read it before the mess.
    clean_members = [{**m, "plan_type": m["plan_type"].strip().upper()} for m in members]
    claims, lines = make_claims(rng, clean_members, providers, n_claims, messy)
    target = Path(out_dir) / batch_id
    target.mkdir(parents=True, exist_ok=True)
    data = {"members": members, "providers": providers, "claims": claims, "claim_lines": lines}
    counts = {}
    for name, cols in FILES.items():
        with open(target / f"{name}.csv", "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=cols)
            writer.writeheader()
            writer.writerows(data[name])
        counts[name] = len(data[name])
    return target, counts


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default="data/landing")
    p.add_argument("--batch-id", default=dt.date.today().strftime("%Y%m%d"))
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--members", type=int, default=2000)
    p.add_argument("--providers", type=int, default=300)
    p.add_argument("--claims", type=int, default=20000)
    args = p.parse_args(argv)
    target, counts = generate(args.out, args.batch_id, args.seed, args.members, args.providers, args.claims)
    print(f"wrote {target}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
