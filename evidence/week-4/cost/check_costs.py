"""Reconcile three original December Cost Explorer exports. No AWS connection."""
import csv
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOTAL = 'Total costs($)'


def read(name):
    with (ROOT / name).open(encoding='utf-8-sig', newline='') as src:
        table = csv.DictReader(src)
        key = table.fieldnames[0]
        rows = {}
        for row in table:
            label = row.pop(key)
            if label in rows or None in row or None in row.values():
                raise ValueError((name, label))
            amounts = {k: Decimal(v or '0') for k, v in row.items()}
            if abs(sum(amounts.values()) - 2 * amounts[TOTAL]) > Decimal('1e-8'):
                raise ValueError(('Row total', name, label))
            rows[label] = amounts
    return rows.pop(next(iter(rows))), rows


def main():
    month, monthly = read('monthly.csv')
    daily_total, services = read('daily.csv')
    usage_total, usage = read('usage.csv')
    if month != daily_total or list(monthly.values()) != [month]:
        raise ValueError('Service totals differ')
    if usage_total[TOTAL] != month[TOTAL]:
        raise ValueError('Usage and service totals differ')
    days = {f'2026-12-{n:02d}' for n in range(1, 32)}
    for total, data in [(daily_total, services), (usage_total, usage)]:
        if set(data) != days:
            raise ValueError('Expected the 31 calendar rows exported by AWS')
        for field, value in total.items():
            if abs(value - sum(row[field] for row in data.values())) > Decimal('1e-8'):
                raise ValueError(('Column total', field))
    for day in sorted(days):
        if services[day][TOTAL] != usage[day][TOTAL]:
            raise ValueError(('Daily total', day))
    value = month[TOTAL]
    print('Account, Dec 2026, as exported on 30 Dec, USD:', value)
    for field in ['Elastic Load Balancing($)', 'VPC($)', 'EC2-Instances($)',
                  'EC2-Other($)', 'Elastic File System($)']:
        print(field, month[field])
    main_cost = month['Elastic Load Balancing($)'] + month['VPC($)']
    print('ELB + VPC:', main_cost, f'({main_cost / value:.2%})')
    for d in ('19', '22', '23', '29'):
        print('2026-12-' + d, services['2026-12-' + d][TOTAL])
    overnight = services['2026-12-22'][TOTAL] + services['2026-12-23'][TOTAL]
    print('22 + 23 Dec:', overnight, f'({overnight / value:.2%})')
    print('PASS. Account totals only. No project allocation tag available.')


if __name__ == '__main__':
    main()
