"""Deterministic, representative samples from the real synthetic Postgres build.

Extract actual rows, not a parallel reimplementation of dbt. Selection deliberately
includes a duplicate, a reversal, a dirty code and the three quarantine reasons.
Only selected columns are shown; loader timestamps are omitted for reproducibility.
"""
import json
from pipeline.load_bronze import psql


def records(sql):
    return json.loads(psql(f"select coalesce(json_agg(s), '[]'::json) from ({sql}) s"))


def num(sql):
    return int(psql(sql))


def demo():
    keys = ['C0009100-1', 'C0009153-1', 'C0000351-1']
    dirty = records("""select b.claim_id || '-' || b.line_number as id
      from bronze.claim_lines b join gold.fct_claim_lines g
        on g.claim_line_id = b.claim_id || '-' || b.line_number
      where b.procedure_code <> upper(trim(b.procedure_code))
      and b.adjustment_seq = '0' and g.adjudication_count = 1
      order by b.claim_line_key limit 1""")[0]['id']
    keys.append(dirty)
    for reason in ['INVALID_NPI', 'UNKNOWN_MEMBER']:
        keys.append(records(f"""select b.claim_id || '-' || b.line_number as id
          from bronze.claim_lines b join silver.int_claims_validated c using (claim_id)
          where c.quarantine_reason = '{reason}' order by b.claim_line_key limit 1""")[0]['id'])
    ks = ','.join("'" + k + "'" for k in sorted(set(keys)))
    ids = ','.join("'" + k.rsplit('-', 1)[0] + "'" for k in sorted(set(keys)))
    line_filter = f"claim_id || '-' || line_number in ({ks})"
    claim_filter = f"claim_id in ({ids})"
    raw_lines = records(f"""select claim_line_key, procedure_code, paid_amount, line_status
      from bronze.claim_lines where {line_filter} order by claim_line_key, procedure_code, paid_amount""")
    raw_claims = records(f"""select claim_id, member_id, provider_npi, service_from_date
      from bronze.claims where {claim_filter} order by claim_id""")
    raw_members = records(f"""select member_id, plan_type, coverage_start, coverage_end from bronze.members
      where member_id in (select member_id from bronze.claims where {claim_filter}) order by member_id""")
    raw_providers = records(f"""select npi, specialty, state from bronze.providers
      where npi in (select provider_npi from bronze.claims where {claim_filter}) order by npi""")
    bronze = records(f"""select claim_line_key, paid_amount, _batch_id, _source_file from bronze.claim_lines
      where {line_filter} order by claim_line_key, paid_amount""")
    silver = records(f"""select claim_line_key, procedure_code, paid_amount, line_status
      from silver.stg_claim_lines where {line_filter} order by claim_line_key""")
    validation = records(f"""select claim_id, member_found, npi_is_valid, within_coverage, quarantine_reason
      from silver.int_claims_validated where {claim_filter} order by claim_id""")
    gold = records(f"""select claim_line_id, plan_type, procedure_code, net_paid_amount, final_line_status
      from gold.fct_claim_lines where claim_line_id in ({ks}) order by claim_line_id""")
    mart = records("""select month, plan_type, member_months, paid_amount, pmpm
      from gold.mart_pmpm where month = '2025-01-01' order by plan_type""")
    assert any(r['procedure_code'] != r['procedure_code'].strip().upper() for r in raw_lines)
    assert len(raw_lines) > len(silver) > len(gold)
    assert {r['quarantine_reason'] for r in validation} == {None, 'OUTSIDE_COVERAGE', 'INVALID_NPI', 'UNKNOWN_MEMBER'}
    return {'source': 'PostgreSQL synthetic batch 20251231, seed 42; selected columns and records',
            'counts': {name: num(f'select count(*) from bronze.{name}') for name in ('members','providers','claims','claim_lines')},
            'raw': {'claim_lines': raw_lines, 'claims': raw_claims, 'members': raw_members, 'providers': raw_providers},
            'bronze': bronze, 'silver': {'events': silver, 'validation': validation},
            'gold': {'facts': gold, 'mart': mart}}
