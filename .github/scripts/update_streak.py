import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

USERNAME = "StrixSid07"
GRAPHQL_URL = "https://api.github.com/graphql"


def graphql_query(query, variables, token):
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=json.dumps({"query": query, "variables": variables}).encode("utf-8"),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "StrixSid07-Streak-Updater",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data["data"]


def fetch_all_contributions(token):
    years_query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionYears
        }
      }
    }
    """
    years_data = graphql_query(years_query, {"login": USERNAME}, token)
    years = sorted(years_data["user"]["contributionsCollection"]["contributionYears"])

    cal_query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """

    days_map = {}
    for year in years:
        dt_from = f"{year}-01-01T00:00:00Z"
        dt_to = f"{year}-12-31T23:59:59Z"
        res = graphql_query(cal_query, {"login": USERNAME, "from": dt_from, "to": dt_to}, token)
        weeks = res["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        for week in weeks:
            for day in week["contributionDays"]:
                days_map[day["date"]] = day["contributionCount"]

    return days_map


def compute_stats(days_map):
    if not days_map:
        return 0, 0, "", 0, ""

    sorted_dates = sorted(days_map.keys())
    total_contributions = sum(days_map.values())

    # Longest streak
    longest = 0
    longest_start = None
    longest_end = None
    curr = 0
    curr_start = None

    prev_date = None
    for d_str in sorted_dates:
        d = datetime.strptime(d_str, "%Y-%m-%d").date()
        count = days_map[d_str]
        if count > 0:
            if prev_date and (d - prev_date).days == 1 and curr > 0:
                curr += 1
            else:
                curr = 1
                curr_start = d
            if curr >= longest:
                longest = curr
                longest_start = curr_start
                longest_end = d
        else:
            curr = 0
            curr_start = None
        prev_date = d

    # Current streak (up to today or yesterday UTC)
    today = datetime.now(timezone.utc).date()
    check_date = today
    if days_map.get(check_date.strftime("%Y-%m-%d"), 0) == 0:
        check_date = today - timedelta(days=1)

    current_streak = 0
    current_end = None
    current_start = None
    while days_map.get(check_date.strftime("%Y-%m-%d"), 0) > 0:
        if current_end is None:
            current_end = check_date
        current_start = check_date
        current_streak += 1
        check_date -= timedelta(days=1)

    def fmt_range(start, end):
        if not start or not end:
            return "N/A"
        if start == end:
            return start.strftime("%b %-d")
        return f"{start.strftime('%b %-d')} - {end.strftime('%b %-d')}"

    first_active = next((d for d in sorted_dates if days_map[d] > 0), sorted_dates[0])
    first_dt = datetime.strptime(first_active, "%Y-%m-%d").date()
    total_range = f"{first_dt.strftime('%b %-d, %Y')} - Present"

    return (
        total_contributions,
        total_range,
        current_streak,
        fmt_range(current_start, current_end),
        longest,
        fmt_range(longest_start, longest_end),
    )


def render_svg(total, total_range, current, current_range, longest, longest_range, is_dark):
    bg = "#0d1117" if is_dark else "#FFFFFF"
    text_main = "#FFFFFF" if is_dark else "#151515"
    text_sub = "#8B949E" if is_dark else "#464646"
    accent = "#00A2FF" if is_dark else "#037FDC"
    divider = "#30363D" if is_dark else "#E4E2E2"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 195" width="495" height="195">
  <rect width="495" height="195" fill="{bg}" rx="6"/>
  <line x1="165" y1="28" x2="165" y2="170" stroke="{divider}" stroke-width="1"/>
  <line x1="330" y1="28" x2="330" y2="170" stroke="{divider}" stroke-width="1"/>

  <!-- Total Contributions -->
  <text x="82.5" y="78" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="28">{total:,}</text>
  <text x="82.5" y="114" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="400" font-size="14">Total Contributions</text>
  <text x="82.5" y="144" text-anchor="middle" fill="{text_sub}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="400" font-size="12">{total_range}</text>

  <!-- Current Streak -->
  <circle cx="247.5" cy="70" r="36" fill="none" stroke="{accent}" stroke-width="5"/>
  <text x="247.5" y="80" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="28">{current}</text>
  <text x="247.5" y="138" text-anchor="middle" fill="{accent}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="14">Current Streak</text>
  <text x="247.5" y="164" text-anchor="middle" fill="{text_sub}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="400" font-size="12">{current_range}</text>

  <!-- Longest Streak -->
  <text x="412.5" y="78" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="28">{longest}</text>
  <text x="412.5" y="114" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="400" font-size="14">Longest Streak</text>
  <text x="412.5" y="144" text-anchor="middle" fill="{text_sub}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="400" font-size="12">{longest_range}</text>
</svg>
"""


def render_telemetry_right_svg(est_hours, active_days, is_dark):
    bg = "#0d1117" if is_dark else "#FFFFFF"
    text_main = "#FFFFFF" if is_dark else "#151515"
    text_sub = "#8B949E" if is_dark else "#464646"
    accent = "#00A2FF" if is_dark else "#037FDC"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 195" width="220" height="195">
  <rect width="220" height="195" fill="{bg}" rx="6"/>
  <text x="110" y="42" text-anchor="middle" fill="{accent}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="13">ENGINEERING HOURS</text>
  <text x="110" y="96" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="26">{est_hours:,}+ hrs</text>
  <text x="110" y="130" text-anchor="middle" fill="{text_main}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="600" font-size="12">{active_days:,} Active Days &amp; R&amp;D</text>
  <text x="110" y="154" text-anchor="middle" fill="{text_sub}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="400" font-size="11">High-Frequency + Deep Work</text>
</svg>
"""


def render_alltime_graph_svg(days_map, is_dark):
    bg = "#0d1117" if is_dark else "#FFFFFF"
    text_main = "#FFFFFF" if is_dark else "#151515"
    text_sub = "#8B949E" if is_dark else "#464646"
    accent = "#00A2FF" if is_dark else "#037FDC"
    grid = "#21262D" if is_dark else "#EAECEF"

    # Aggregate by YYYY-MM
    monthly = {}
    for d_str, count in days_map.items():
        ym = d_str[:7]
        monthly[ym] = monthly.get(ym, 0) + count

    sorted_months = sorted(monthly.keys())
    # Trim leading zero months
    while sorted_months and monthly[sorted_months[0]] == 0:
        sorted_months.pop(0)

    if not sorted_months:
        sorted_months = [datetime.now(timezone.utc).strftime("%Y-%m")]
        monthly[sorted_months[0]] = 0

    values = [monthly[m] for m in sorted_months]
    max_val = max(values) if max(values) > 0 else 10
    # Round max_val up nicely
    step_y = max(50, ((max_val // 4) // 50 + 1) * 50)
    y_top = step_y * 4

    w, h = 960, 300
    pad_l, pad_r, pad_t, pad_b = 65, 35, 55, 45
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    n = len(values)
    pts = []
    for i, val in enumerate(values):
        x = pad_l + (i * plot_w / max(n - 1, 1))
        y = pad_t + plot_h - (val / y_top) * plot_h
        pts.append((x, y, val, sorted_months[i]))

    line_d = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f},{y:.1f}" for i, (x, y, _, _) in enumerate(pts))
    area_d = f"{line_d} L {pts[-1][0]:.1f},{pad_t + plot_h:.1f} L {pts[0][0]:.1f},{pad_t + plot_h:.1f} Z"

    grid_lines = []
    for k in range(5):
        val_k = k * step_y
        yk = pad_t + plot_h - (val_k / y_top) * plot_h
        grid_lines.append(f'<line x1="{pad_l}" y1="{yk:.1f}" x2="{w - pad_r}" y2="{yk:.1f}" stroke="{grid}" stroke-dasharray="3,3" stroke-width="1"/>')
        grid_lines.append(f'<text x="{pad_l - 10}" y="{yk + 4:.1f}" text-anchor="end" fill="{text_sub}" font-family="\'Segoe UI\', Ubuntu, sans-serif" font-size="11">{val_k}</text>')

    x_labels = []
    label_step = max(1, n // 10)
    for i, (x, y, val, ym) in enumerate(pts):
        if i % label_step == 0 or i == n - 1:
            dt = datetime.strptime(ym, "%Y-%m")
            lbl = dt.strftime("%b '%y")
            x_labels.append(f'<text x="{x:.1f}" y="{pad_t + plot_h + 20}" text-anchor="middle" fill="{text_sub}" font-family="\'Segoe UI\', Ubuntu, sans-serif" font-size="11">{lbl}</text>')

    dots = []
    for x, y, val, _ in pts:
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{accent}" stroke="{bg}" stroke-width="1.5"/>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <defs>
    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0.01"/>
    </linearGradient>
  </defs>
  <rect width="{w}" height="{h}" fill="{bg}" rx="6"/>
  <text x="{w / 2}" y="28" text-anchor="middle" fill="{accent}" font-family="'Segoe UI', Ubuntu, sans-serif" font-weight="700" font-size="15">Siddharth Sutariya's All-Time Contribution Velocity (Start - Present)</text>
  {''.join(grid_lines)}
  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{line_d}" fill="none" stroke="{accent}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
  {''.join(dots)}
  {''.join(x_labels)}
</svg>
"""


def main():
    token = os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GH_TOKEN environment variable is required")

    days_map = fetch_all_contributions(token)
    stats = compute_stats(days_map)

    active_days = sum(1 for v in days_map.values() if v > 0)
    total_contribs = stats[0]
    # Estimate engineering + research hours from active days & commit volume
    raw_hours = active_days * 8 + int(total_contribs * 0.5)
    est_hours = (raw_hours // 50) * 50

    os.makedirs("assets", exist_ok=True)
    with open("assets/streak-light.svg", "w") as f:
        f.write(render_svg(*stats, is_dark=False))
    with open("assets/streak-dark.svg", "w") as f:
        f.write(render_svg(*stats, is_dark=True))
    with open("assets/telemetry-right-light.svg", "w") as f:
        f.write(render_telemetry_right_svg(est_hours, active_days, is_dark=False))
    with open("assets/telemetry-right-dark.svg", "w") as f:
        f.write(render_telemetry_right_svg(est_hours, active_days, is_dark=True))
    with open("assets/activity-alltime-light.svg", "w") as f:
        f.write(render_alltime_graph_svg(days_map, is_dark=False))
    with open("assets/activity-alltime-dark.svg", "w") as f:
        f.write(render_alltime_graph_svg(days_map, is_dark=True))

    print(f"Updated SVGs: total={total_contribs}, current={stats[2]}, longest={stats[4]}, hours={est_hours}+")


if __name__ == "__main__":
    main()
