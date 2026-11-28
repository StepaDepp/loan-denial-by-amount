"""Пересчитать таблицы и рисунок из сохранённого снимка HMDA."""
import csv
import hashlib
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data/decisions.csv'
RESULTS = ROOT / 'results'
DIGEST = '496a279949f3b44f4ba28a38a7e63fecf9b9a75576da010bd151b2d430148531'


def load_data():
    if hashlib.sha256(DATA.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Контрольная сумма исходного CSV изменилась')
    with DATA.open(encoding='utf-8', newline='') as stream:
        records = list(csv.DictReader(stream))
    assert len(records) == len({r['source_row'] for r in records}) == 6830
    assert all(r['activity_year'] == '2023' and r['county_code'] == '11001' for r in records)
    rows = [(float(r['loan_amount']), int(r['action_taken'])) for r in records]
    assert all(amount > 0 for amount, _ in rows)
    assert Counter(code for _, code in rows) == {1: 5956, 2: 183, 3: 691}
    return rows


def calculate(db, rows, step):
    sql = (ROOT / 'analysis.sql').read_text(encoding='utf-8')
    groups = []
    for lower, count, refused in db.execute(sql, {'step': step}):
        upper = lower + step if lower < 1000000 else None
        # Независимая сверка SQL по обеим границам каждого интервала.
        codes = [code for amount, code in rows
                 if amount >= lower and (upper is None or amount < upper)]
        assert (len(codes), codes.count(3)) == (count, refused)
        groups.append((lower, upper, count, refused, round(100 * refused / count, 4)))
    assert sum(g[2] for g in groups) == len(rows)
    return groups


def draw_chart(groups):
    elements = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="360" viewBox="0 0 760 360">',
                '<rect width="100%" height="100%" fill="#faf9f5"/>',
                '<g font-family="Arial, sans-serif" fill="#183648">',
                '<text x="24" y="36" font-size="23">Доля отказов по сумме кредита</text>',
                '<text x="24" y="66" font-size="15">Сумма в тыс. USD · Округ Колумбия, 2023</text>']
    for i, (lower, upper, _, _, pct) in enumerate(groups):
        label = f'{lower//1000} – &lt;{upper//1000}' if upper else '1 000 и более'
        y = 107 + i * 48
        width = 20 * pct
        elements.extend([f'<text x="24" y="{y}">{label}</text>',
                         f'<rect x="170" y="{y-17}" width="{width:.2f}" height="22" fill="#23796f"/>',
                         f'<text x="{178+width:.2f}" y="{y}">{pct:.2f} %</text>'])
    elements.append('<text x="24" y="338" font-size="14">Источник: CFPB/FFIEC, HMDA · 6 830 решений</text></g></svg>')
    (RESULTS / 'denials.svg').write_text('\n'.join(elements), encoding='utf-8')


def main():
    rows = load_data()
    RESULTS.mkdir(exist_ok=True)
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE decisions (loan_amount REAL, action_taken INTEGER)')
        db.executemany('INSERT INTO decisions VALUES (?, ?)', rows)
        for step in (250000, 200000):
            groups = calculate(db, rows, step)
            with (RESULTS / f'bands_{step}.csv').open('w', encoding='utf-8', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(('lower_usd_inclusive', 'upper_usd_exclusive', 'decisions', 'denials', 'denial_pct'))
                writer.writerows(groups)
            if step == 250000:
                draw_chart(groups)
    print('Сверка пройдена: 6 830 решений, 691 отказ, две разбивки.')


if __name__ == '__main__':
    main()
