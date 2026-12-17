"""Plain-English labels for component names (same style as the lists in MB Edge reports)."""
import re
IDX = {'SP500': 'S&P 500', 'OTC': 'NASDAQ', 'NDX100': 'NASDAQ 100', 'R2K': 'Russell 2000', 'SOX': 'Semis (SOX)',
       'NYSE': 'NYSE', 'VIX': 'VIX', 'VXN': 'VXN'}


def label(name):
    lag = ''
    m = re.match(r'(.*)_(\d+)DaysAgo$', name)
    if m:
        name, lag = m.group(1), f'{m.group(2)} days ago, '
    tag, rest = name.split('_', 1)
    ix = IDX.get(tag, tag)
    pats = [
        (r'(\d+)DayROC_(\d+)DayMax', lambda g: f'{ix} {g[0]}-day gain greatest in {g[1]} days'),
        (r'(\d+)DayROC_(\d+)DayMin', lambda g: f'{ix} {g[0]}-day decline greatest in {g[1]} days'),
        (r'(\d+)DayROC_Below_m([\d.]+)', lambda g: f'{ix} down {g[1]}% or more in {g[0]} day(s)'),
        (r'(\d+)DayROC_Above_([\d.]+)', lambda g: f'{ix} up {g[1]}% or more in {g[0]} days'),
        (r'DECLINE_(\d+)_HeldLow_(\d+)', lambda g: f'{ix} fell {g[0]}%+ from its 1-year high and has held its low for {g[1]} days'),
        (r'UP_8OutOf8', lambda g: f'{ix} up 8 days in a row'),
        (r'UP_7OutOf8', lambda g: f'{ix} up 7 of the last 8 days'),
        (r'DN_8OutOf9', lambda g: f'{ix} down 8 of the last 9 days'),
        (r'New(\d+)DayLow', lambda g: f'{ix} at a {g[0]}-day closing low'),
        (r'Up2Days_1.25', lambda g: f'{ix} up 1.25%+ two days running'),
        (r'5DayVol_(\d+)DayHigh', lambda g: f'{ix} 5-day average volume at a {g[0]}-day high'),
        (r'UpOnHigherVol', lambda g: f'{ix} up on 25%+ higher volume'),
        (r'RangeBelow_2', lambda g: f'{ix} closed in the bottom 2% of its daily range'),
        (r'RangeAbove_98', lambda g: f'{ix} closed in the top 2% of its daily range'),
        (r'NetUpVol5_Below_m(\d+)', lambda g: f'NYSE 5-day net up volume below -{g[0]}% of total'),
        (r'NetUpVol5_Above_(\d+)', lambda g: f'NYSE 5-day net up volume above +{g[0]}% of total'),
        (r'ReverseThrust5_Below_0.4', lambda g: 'NYSE 5-day advances/declines below 0.4 (reverse breadth thrust)'),
        (r'Thrust5_Above_2', lambda g: 'NYSE 5-day advances/declines above 2 (breadth thrust)'),
        (r'10to1_UpVolDay', lambda g: 'NYSE 10-to-1 up-volume day'),
        (r'9to1_DownVolDay', lambda g: 'NYSE 9-to-1 down-volume day'),
        (r'Two10to1_in10', lambda g: 'two NYSE 10-to-1 up-volume days within 10 days'),
        (r'ZweigThrust', lambda g: 'Zweig breadth thrust (10-day A/D from <40% to >61.5%)'),
        (r'TRIN10_Above_1.5', lambda g: 'NYSE 10-day TRIN above 1.5'),
        (r'TRIN1_Above_3', lambda g: 'NYSE TRIN above 3 on the day'),
        (r'Up10Pct_2Days', lambda g: f'{ix} up 10%+ two days running'),
        (r'3_45_Dev_Above_135', lambda g: f'{ix} 3-day average 35%+ above its 45-day average'),
        (r'Above_40', lambda g: f'{ix} at 40 or higher'),
    ]
    for p, f in pats:
        m = re.fullmatch(p, rest)
        if m:
            return lag + f(m.groups())
    return lag + name
