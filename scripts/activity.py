"""Render the public GitHub calendar. Run from the repository root."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
import json
import os
import time
import xml.etree.ElementTree as ET

USER = "lsreejith443-gif"
COLORS = ["#1a263a", "#1468c6", "#42b9ff", "#ff7883", "#ff304a"]
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
DAY = timedelta(days=1)


def api_calendar():
    query = """
    query($user: String!) {
      user(login: $user) {
        contributionsCollection {
          contributionCalendar { weeks { contributionDays { date contributionLevel } } }
        }
      }
    }"""
    request = Request("https://api.github.com/graphql",
                      data=json.dumps({"query": query, "variables": {"user": USER}}).encode(),
                      headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=25) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError("Calendar query failed")
    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return {date.fromisoformat(d["date"]): LEVELS.index(d["contributionLevel"])
            for week in calendar["weeks"] for d in week["contributionDays"]}


class PublicCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "td" and "data-date" in fields and "data-level" in fields:
            self.days[date.fromisoformat(fields["data-date"])] = int(fields["data-level"])


def public_calendar():
    parser = PublicCalendar()
    with urlopen(f"https://github.com/users/{USER}/contributions", timeout=25) as response:
        parser.feed(response.read().decode())
    return parser.days


def render(days, today):
    end = max(days)
    if not (today - DAY <= end <= today and 365 <= len(days) <= 372
            and (end - min(days)).days + 1 == len(days)
            and all(level in range(5) for level in days.values())):
        raise ValueError("Incomplete or stale contribution calendar")
    start = end - (364 + (end.weekday() + 1) % 7) * DAY
    header = Path("scripts/activity-header.svg.in").read_text().rstrip()
    parts = [header, f'Past year  /  {end:%d %b %Y}</text>']
    for index in range((end - start).days + 1):
        day = start + index * DAY
        if day not in days:
            continue
        x, y = divmod(index, 7)
        color = COLORS[days[day]]
        parts.append(f'<path fill="{color}" d="M{30+x*17} {69+y*17}h14v14h-14z" '
                     f'style="animation-delay:{x*.025+y*.04:.2f}s" class="in"/>')
    svg = "".join(parts) + "</svg>\n"
    ET.fromstring(svg)
    return svg


if __name__ == "__main__":
    for source in [api_calendar, public_calendar, public_calendar]:
        try:
            days = source()
            svg = render(days, datetime.now(timezone.utc).date())
        except Exception as error:
            print(f"{source.__name__} failed: {type(error).__name__}")
            time.sleep(3)
            continue
        Path("assets/activity.svg").write_text(svg, encoding="utf-8")
        print(f"{source.__name__}: {len(days)} days through {max(days)}")
        break
    else:
        raise SystemExit("Calendar unavailable. Keeping previous image.")
