"""
Static Site Builder for Feast (GitHub Pages deployment).

Fetches today's and tomorrow's Purdue HFS dining court menus, pre-computes
exact meal recommendations across all active meal-hour windows, all 4 modes
(Healthy, Balanced, Yummy, Pure Health), and all 11 single dietary/allergen
filters, and outputs a self-contained static site into `_site/`.
"""

import argparse
import json
import os
import shutil
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta
from jinja2 import Environment, FileSystemLoader

from purdue_menus_full_analysis import (
    PURDUE_TZ,
    _parse_api_time,
    get_daily_menus,
    get_purdue_now,
    recommend_meals,
)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

MODES = ['High', 'Mid', 'Low', 'Extreme']

DIETARY_FILTERS = [
    'vegetarian',
    'vegan',
    'gluten-free',
    'dairy-free',
    'egg-free',
    'soy-free',
    'peanut-free',
    'tree-nut-free',
    'shellfish-free',
    'fish-free',
    'sesame-free',
]

FEAST_FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#F7F3EE"/>
  <g transform="translate(55.45, 165.98) scale(0.43)">
    <path d="M 74.0 140.7 L 218.0 141.0 L 224.1 144.0 L 223.0 194.2 L 152.0 195.5 L 147.0 198.2 L 147.0 239.0 L 215.0 241.4 L 217.2 246.0 L 217.5 282.0 L 216.1 293.0 L 212.0 296.3 L 147.0 298.0 L 147.0 378.0 L 143.0 383.5 L 74.0 383.5 L 74.0 380.0 L 74.0 350.0 L 74.0 290.0 L 74.0 159.0 L 74.0 144.0 L 74.0 140.7 Z" fill="#C84B31"/>
    <path d="M 314.5 205.8 L 331.8 206.1 L 346.0 208.0 L 357.6 211.6 L 362.9 214.3 L 372.4 221.3 L 380.6 230.2 L 387.4 240.8 L 392.8 253.2 L 396.7 267.8 L 398.1 275.2 L 399.5 289.9 L 399.0 307.6 L 397.9 312.6 L 396.3 314.1 L 390.3 316.1 L 377.7 317.0 L 307.8 317.0 L 302.3 317.4 L 300.2 319.6 L 301.1 321.6 L 302.5 323.0 L 312.0 330.0 L 320.8 334.2 L 330.5 336.7 L 339.0 338.0 L 345.5 338.2 L 371.9 334.2 L 378.5 335.5 L 383.1 339.7 L 385.6 346.8 L 386.0 364.8 L 385.2 374.2 L 384.3 375.7 L 377.8 378.9 L 358.2 383.8 L 342.1 385.9 L 327.9 385.7 L 307.5 384.3 L 290.6 382.2 L 284.6 380.9 L 276.1 377.6 L 267.6 373.1 L 259.4 367.5 L 252.1 361.3 L 245.8 354.4 L 240.3 346.6 L 233.6 332.4 L 230.2 320.4 L 228.1 309.2 L 227.4 299.8 L 228.1 289.6 L 230.0 278.0 L 232.8 267.1 L 236.5 257.8 L 244.0 244.2 L 250.3 235.6 L 257.1 228.2 L 267.9 219.3 L 275.4 214.7 L 283.8 210.9 L 293.5 208.0 L 299.5 206.9 L 314.5 205.8 Z M 315.8 248.6 L 312.8 249.9 L 309.8 252.2 L 305.4 258.1 L 301.0 269.5 L 300.7 273.4 L 301.8 275.8 L 304.0 276.9 L 310.9 277.4 L 329.0 277.4 L 336.5 276.7 L 338.4 273.9 L 338.5 270.2 L 335.5 260.0 L 332.5 254.1 L 329.4 250.9 L 325.7 249.1 L 321.4 248.3 L 315.8 248.6 Z" fill="#C84B31" fill-rule="evenodd"/>
    <path d="M 492.6 205.2 L 507.6 205.9 L 520.6 207.9 L 526.4 209.5 L 536.8 213.7 L 545.6 219.4 L 553.2 226.7 L 559.5 235.6 L 564.2 244.7 L 567.2 253.5 L 569.5 264.9 L 571.7 280.0 L 572.4 291.4 L 572.7 345.8 L 572.0 373.5 L 571.5 379.7 L 570.9 380.9 L 558.9 382.4 L 547.5 382.8 L 521.0 382.9 L 508.7 382.0 L 507.1 379.7 L 506.5 377.4 L 505.4 367.6 L 503.9 363.0 L 500.5 364.5 L 486.9 376.0 L 474.9 382.6 L 466.2 385.0 L 461.8 385.6 L 453.3 386.1 L 445.6 385.8 L 431.8 381.8 L 421.5 376.7 L 414.0 370.6 L 411.3 367.2 L 406.9 359.5 L 403.8 350.8 L 402.1 341.4 L 401.7 331.5 L 403.2 318.0 L 405.4 310.1 L 409.0 302.8 L 413.6 296.0 L 418.8 290.3 L 424.8 285.4 L 431.6 281.1 L 443.6 275.9 L 458.8 272.4 L 496.8 267.9 L 500.3 267.0 L 501.9 266.2 L 502.5 265.0 L 501.1 261.1 L 496.4 256.3 L 489.2 252.7 L 479.6 250.8 L 473.9 250.7 L 460.5 252.4 L 424.7 261.1 L 420.5 261.3 L 418.1 260.5 L 417.1 255.2 L 417.1 242.9 L 418.0 227.4 L 419.2 219.8 L 421.5 217.9 L 431.0 213.8 L 444.2 210.6 L 474.7 206.2 L 492.6 205.2 Z M 493.9 303.1 L 484.9 304.7 L 477.9 306.8 L 472.8 309.3 L 469.4 312.1 L 466.7 316.5 L 465.7 322.2 L 466.6 329.5 L 467.9 332.2 L 469.2 333.4 L 476.5 336.7 L 483.6 337.7 L 490.5 335.3 L 495.4 331.5 L 498.4 327.4 L 501.3 321.4 L 504.0 313.4 L 505.7 305.5 L 504.5 303.1 L 502.6 302.3 L 493.9 303.1 Z" fill="#C84B31" fill-rule="evenodd"/>
    <path d="M 673.5 204.7 L 687.1 206.0 L 699.2 207.9 L 709.1 210.2 L 714.9 212.9 L 715.8 219.6 L 715.7 233.4 L 715.0 245.3 L 713.9 252.6 L 710.9 254.4 L 705.5 255.0 L 697.6 254.3 L 678.9 251.2 L 667.4 250.8 L 659.7 253.9 L 658.2 255.2 L 656.7 258.3 L 656.8 259.8 L 658.4 262.9 L 661.7 265.1 L 693.6 280.3 L 706.4 287.7 L 714.2 294.1 L 719.0 299.8 L 721.6 305.2 L 723.8 312.4 L 725.3 321.5 L 725.2 327.0 L 723.0 339.8 L 720.0 350.2 L 718.4 353.9 L 711.8 362.2 L 698.4 373.4 L 689.0 378.5 L 676.1 383.0 L 661.2 384.9 L 628.0 385.0 L 609.0 383.1 L 590.4 378.7 L 587.7 377.3 L 586.8 376.0 L 585.7 367.0 L 585.9 336.5 L 586.2 333.1 L 587.9 330.1 L 589.6 329.4 L 592.8 329.9 L 624.8 337.4 L 638.9 338.7 L 653.9 336.4 L 657.1 334.3 L 658.5 331.4 L 658.0 329.1 L 656.4 326.6 L 651.8 322.8 L 624.0 311.0 L 608.4 303.2 L 602.9 299.4 L 595.3 291.4 L 589.6 281.8 L 586.1 271.5 L 584.7 264.2 L 586.1 255.1 L 590.6 241.5 L 595.7 232.6 L 602.2 224.6 L 609.4 218.2 L 617.6 213.5 L 627.1 209.7 L 643.0 205.9 L 660.4 204.4 L 673.5 204.7 Z" fill="#C84B31"/>
    <path d="M 815.9 174.8 L 819.1 175.0 L 820.4 176.0 L 822.9 196.5 L 825.3 202.5 L 829.4 206.6 L 835.2 208.8 L 855.3 210.6 L 857.0 211.8 L 858.1 214.5 L 857.6 241.6 L 856.2 254.9 L 855.2 257.9 L 847.3 259.3 L 829.8 260.1 L 826.0 260.9 L 823.7 262.1 L 822.2 267.2 L 821.5 280.2 L 821.7 298.1 L 822.7 311.5 L 824.9 323.9 L 826.6 327.8 L 829.7 331.1 L 833.3 332.3 L 850.3 331.5 L 856.2 332.2 L 856.9 335.3 L 857.8 349.1 L 857.3 377.5 L 855.4 380.1 L 853.5 381.2 L 831.4 384.8 L 823.1 385.4 L 806.6 385.0 L 798.4 384.1 L 785.4 381.4 L 780.8 379.8 L 774.1 375.9 L 768.6 371.5 L 764.1 366.2 L 757.1 353.4 L 753.6 344.8 L 751.8 337.9 L 750.8 320.5 L 750.0 275.1 L 748.6 260.8 L 747.6 260.1 L 742.7 259.1 L 730.3 258.5 L 725.7 256.7 L 724.8 255.2 L 723.8 245.7 L 724.0 219.5 L 725.1 211.2 L 731.1 209.6 L 741.2 208.7 L 745.6 206.6 L 748.8 203.0 L 750.6 197.8 L 751.2 191.0 L 755.5 185.5 L 763.5 181.4 L 775.2 178.6 L 815.9 174.8 Z" fill="#C84B31"/>
    <path d="M 858.8 32.6 L 863.3 32.4 L 865.9 33.2 L 866.5 33.9 L 866.8 37.1 L 866.1 61.2 L 865.2 70.9 L 862.5 87.9 L 858.1 102.2 L 851.4 115.9 L 843.1 128.3 L 835.0 137.4 L 826.4 143.9 L 815.6 150.0 L 809.4 152.8 L 795.4 157.2 L 779.4 159.8 L 767.4 160.5 L 761.5 159.3 L 760.2 157.6 L 759.8 155.2 L 761.8 148.0 L 765.7 139.8 L 771.2 131.4 L 782.6 119.9 L 809.1 97.7 L 818.5 89.0 L 819.9 86.9 L 818.1 87.3 L 804.8 95.0 L 793.2 102.4 L 776.0 114.8 L 770.2 119.7 L 762.4 128.6 L 749.6 146.6 L 746.2 150.1 L 743.6 150.5 L 742.1 147.7 L 741.4 141.8 L 741.5 129.2 L 743.4 115.5 L 746.3 103.0 L 749.9 92.5 L 754.4 83.2 L 759.7 75.0 L 766.8 67.0 L 776.0 59.0 L 785.2 52.4 L 793.7 47.6 L 799.2 45.4 L 813.9 40.7 L 831.2 36.4 L 843.8 34.0 L 858.8 32.6 Z" fill="#1D8A5A"/>
  </g>
</svg>
"""


def _extract_intervals(items: list[dict], target_date) -> list[tuple[int, int]]:
    """
    Finds every unique meal-period start/end boundary for `target_date` and
    partitions the 24-hour day into exact intervals `[start_min, end_min)`
    where the active courts and dishes remain constant.
    """
    boundaries = {0, 1440}
    for it in items:
        s_dt = _parse_api_time(str(it.get('start_time') or ''), target_date)
        e_dt = _parse_api_time(str(it.get('end_time') or ''), target_date)
        if not s_dt or not e_dt:
            continue
        s_min = s_dt.hour * 60 + s_dt.minute
        e_min = e_dt.hour * 60 + e_dt.minute
        if e_min <= s_min:
            e_min = 1440
        boundaries.add(max(0, min(1440, s_min)))
        boundaries.add(max(0, min(1440, e_min)))

    sorted_b = sorted(boundaries)
    return [(sorted_b[i], sorted_b[i + 1]) for i in range(len(sorted_b) - 1)]


def _compute_filter_bundle(args: tuple) -> tuple[str, dict]:
    """Worker function that pre-computes all intervals x 4 modes for one filter key."""
    date_str, filter_key, dietary_filters, intervals, items = args
    target_date = datetime.strptime(date_str, '%Y-%m-%d').date()

    # Build a lookup of (location, start_min) -> (end_min, meal_period) for accurate closing-soon UI updates
    court_windows: dict[str, list[tuple[int, int, str]]] = {}
    for it in items:
        loc = it.get('location', '')
        s_dt = _parse_api_time(str(it.get('start_time') or ''), target_date)
        e_dt = _parse_api_time(str(it.get('end_time') or ''), target_date)
        if not s_dt or not e_dt:
            continue
        s_min = s_dt.hour * 60 + s_dt.minute
        e_min = e_dt.hour * 60 + e_dt.minute
        if e_min <= s_min:
            e_min = 1440
        mp = it.get('meal_period', 'Meal')
        entry = (s_min, e_min, mp)
        if entry not in court_windows.setdefault(loc, []):
            court_windows[loc].append(entry)

    interval_payloads = []
    for start_min, end_min in intervals:
        probe_dt = datetime(
            target_date.year,
            target_date.month,
            target_date.day,
            start_min // 60,
            start_min % 60,
            tzinfo=PURDUE_TZ,
        )
        modes_map = {}
        for mode in MODES:
            res = recommend_meals(
                health_intensity=mode,
                dri_enabled=False,
                dietary_filters=dietary_filters,
                current_time=probe_dt,
                prebuilt_items=items,
            )
            # Annotate each court with exact end_min / meal_period so browser can switch
            # between "<Meal> until X" and "Closes at X" within 30 minutes dynamically.
            for rec in res.get('recommendations', []):
                loc = rec.get('location', '')
                if rec.get('is_open_now'):
                    for s_m, e_m, mp in court_windows.get(loc, []):
                        if s_m <= start_min < e_m:
                            rec['end_minutes'] = e_m
                            rec['meal_period'] = mp
                            break
            modes_map[mode] = res

        interval_payloads.append({
            'start_min': start_min,
            'end_min': end_min,
            'modes': modes_map,
        })

    return filter_key, {
        'date': date_str,
        'filter': filter_key,
        'intervals': interval_payloads,
    }


def _write_json(path: str, payload: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, separators=(',', ':'))


def build_static_site(out_dir: str, days: int = 2, use_cache: bool = False, include_single_filters: bool = True) -> None:
    t0 = time.time()
    out_abs = os.path.abspath(out_dir)
    if os.path.exists(out_abs):
        shutil.rmtree(out_abs)
    os.makedirs(out_abs, exist_ok=True)

    # 1. Prevent Jekyll processing on GitHub Pages
    with open(os.path.join(out_abs, '.nojekyll'), 'w', encoding='utf-8') as f:
        f.write('')

    # 2. Copy static icons, favicon, manifest, and Python analyzer (for multi-filter Pyodide fallback)
    static_src = os.path.join(BASE_DIR, 'static')
    for fname in ('apple-touch-icon.png', 'icon-192.png', 'icon-512.png'):
        src = os.path.join(static_src, fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(out_abs, fname))

    with open(os.path.join(out_abs, 'favicon.svg'), 'w', encoding='utf-8') as f:
        f.write(FEAST_FAVICON_SVG)

    manifest = {
        'name': 'Feast — Purdue Campus Dining',
        'short_name': 'Feast',
        'description': 'Fast, clean campus dining meal recommendations at Purdue University.',
        'start_url': './',
        'display': 'standalone',
        'background_color': '#F7F3EE',
        'theme_color': '#F7F3EE',
        'icons': [
            {'src': './apple-touch-icon.png?v=6', 'sizes': '180x180', 'type': 'image/png', 'purpose': 'any'},
            {'src': './icon-192.png?v=6', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any maskable'},
            {'src': './icon-512.png?v=6', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any maskable'},
            {'src': './favicon.svg?v=6', 'sizes': '512x512', 'type': 'image/svg+xml', 'purpose': 'any maskable'},
        ],
    }
    _write_json(os.path.join(out_abs, 'manifest.webmanifest'), manifest)

    py_dir = os.path.join(out_abs, 'py')
    os.makedirs(py_dir, exist_ok=True)
    shutil.copy2(
        os.path.join(BASE_DIR, 'purdue_menus_full_analysis.py'),
        os.path.join(py_dir, 'purdue_menus_full_analysis.py'),
    )

    # 3. Render static index.html using the exact same Jinja template as Flask
    env = Environment(loader=FileSystemLoader(os.path.join(BASE_DIR, 'templates')))
    template = env.get_template('index.html')
    rendered_html = template.render(static_mode=True, users_today='—')
    with open(os.path.join(out_abs, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(rendered_html)

    # 4. Fetch menus & pre-compute plates for today (+ tomorrow for seamless midnight rollover)
    now = get_purdue_now()
    available_dates = []
    precomputed_filters = list(DIETARY_FILTERS) if include_single_filters else []

    max_workers = min(4, os.cpu_count() or 2)

    for offset in range(days):
        target_date = now.date() + timedelta(days=offset)
        date_str = target_date.strftime('%Y-%m-%d')
        print(f'[Feast Static Build] Fetching Purdue menus for {date_str}...')
        items, from_cache = get_daily_menus(
            force_refresh=not use_cache,
            target_date=date_str,
        )
        print(f'  -> Loaded {len(items)} items (from_cache={from_cache})')

        day_dir = os.path.join(out_abs, 'data', date_str)
        os.makedirs(day_dir, exist_ok=True)

        # Save raw daily menu items for in-browser multi-filter Pyodide engine
        _write_json(os.path.join(day_dir, 'daily_menu.json'), {
            'date': date_str,
            'items': items,
        })

        intervals = _extract_intervals(items, target_date)
        print(f'  -> Intervals for {date_str}: {intervals}')

        tasks = [(date_str, 'default', [], intervals, items)]
        if include_single_filters:
            for tag in DIETARY_FILTERS:
                tasks.append((date_str, f'filter_{tag}', [tag], intervals, items))

        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(_compute_filter_bundle, task) for task in tasks]
            for fut in as_completed(futures):
                filter_key, bundle = fut.result()
                _write_json(os.path.join(day_dir, f'{filter_key}.json'), bundle)

        available_dates.append(date_str)
        print(f'  -> Pre-computed {len(tasks)} filter bundles for {date_str}')

    # 5. Write data manifest
    _write_json(os.path.join(out_abs, 'data', 'manifest.json'), {
        'generated_at': now.isoformat(),
        'default_date': available_dates[0] if available_dates else now.strftime('%Y-%m-%d'),
        'available_dates': available_dates,
        'modes': MODES,
        'precomputed_filters': precomputed_filters,
    })

    elapsed = time.time() - t0
    print(f'[Feast Static Build] Complete in {elapsed:.1f}s -> {out_abs}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Build static Feast site for GitHub Pages.')
    parser.add_argument('--out', default='_site', help='Output directory (default: _site)')
    parser.add_argument('--days', type=int, default=2, help='Number of days to pre-compute starting today (default: 2)')
    parser.add_argument('--use-cache', action='store_true', help='Reuse local menu cache files when present')
    parser.add_argument('--skip-single-filters', action='store_true', help='Only pre-compute default plates (faster local preview)')
    args = parser.parse_args()

    build_static_site(
        out_dir=args.out,
        days=args.days,
        use_cache=args.use_cache,
        include_single_filters=not args.skip_single_filters,
    )
