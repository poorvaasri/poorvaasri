import os
import requests

USERNAME = "poorvaasri"
TOKEN = os.environ["GH_TOKEN"]
REST_HEADERS = {"Authorization": f"token {TOKEN}", "Accept": "application/vnd.github+json"}
GQL_HEADERS = {"Authorization": f"bearer {TOKEN}"}


def get_user():
    r = requests.get(f"https://api.github.com/users/{USERNAME}", headers=REST_HEADERS)
    r.raise_for_status()
    return r.json()


def get_repos():
    repos, page = [], 1
    while True:
        r = requests.get(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100&page={page}",
            headers=REST_HEADERS,
        )
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def get_contributions():
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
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
    r = requests.post(
        "https://api.github.com/graphql",
        json={"query": query, "variables": {"login": USERNAME}},
        headers=GQL_HEADERS,
    )
    r.raise_for_status()
    data = r.json()["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d for w in data["weeks"] for d in w["contributionDays"]]
    streak = 0
    for d in reversed(days):
        if d["contributionCount"] > 0:
            streak += 1
        else:
            break
    return data["totalContributions"], streak


def build_svg(public_repos, followers, total_stars, total_contrib, streak, top_langs):
    lang_rows = ""
    max_count = max((c for _, c in top_langs), default=1)
    for i, (lang, count) in enumerate(top_langs):
        y = 210 + i * 24
        bar_w = int(20 + (count / max_count) * 220)
        lang_rows += f'''
        <text x="30" y="{y}" font-family="monospace" font-size="13" fill="#c9c9cf">{lang}</text>
        <rect x="150" y="{y - 12}" width="{bar_w}" height="10" rx="5" fill="#00e0e0" opacity="0.85"/>
        <text x="{150 + bar_w + 10}" y="{y}" font-family="monospace" font-size="11" fill="#6f6f76">{count} repo(s)</text>'''

    svg = f'''<svg width="760" height="{230 + len(top_langs) * 24 + 20}" viewBox="0 0 760 {230 + len(top_langs) * 24 + 20}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="1.6" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <rect width="760" height="{230 + len(top_langs) * 24 + 20}" fill="#0a0a0c"/>
  <rect x="0.5" y="0.5" width="759" height="{229 + len(top_langs) * 24 + 19}" fill="none" stroke="#1e1e22"/>

  <text x="20" y="28" font-family="monospace" font-size="13" fill="#6f6f76">$ gh api --self-hosted --verified --live</text>
  <circle cx="735" cy="24" r="4" fill="#00e0e0" filter="url(#glow)">
    <animate attributeName="opacity" values="1;0.2;1" dur="1.6s" repeatCount="indefinite"/>
  </circle>

  <text x="30" y="70" font-family="monospace" font-size="17" fill="#ff3131" filter="url(#glow)">Public Repos</text>
  <text x="230" y="70" font-family="monospace" font-size="17" fill="#ffffff">{public_repos}</text>

  <text x="30" y="98" font-family="monospace" font-size="17" fill="#ff3131" filter="url(#glow)">Total Stars</text>
  <text x="230" y="98" font-family="monospace" font-size="17" fill="#ffffff">{total_stars}</text>

  <text x="30" y="126" font-family="monospace" font-size="17" fill="#ff3131" filter="url(#glow)">Followers</text>
  <text x="230" y="126" font-family="monospace" font-size="17" fill="#ffffff">{followers}</text>

  <text x="400" y="70" font-family="monospace" font-size="17" fill="#00e0e0" filter="url(#glow)">Contributions (1y)</text>
  <text x="640" y="70" font-family="monospace" font-size="17" fill="#ffffff">{total_contrib}</text>

  <text x="400" y="98" font-family="monospace" font-size="17" fill="#00e0e0" filter="url(#glow)">Current Streak</text>
  <text x="640" y="98" font-family="monospace" font-size="17" fill="#ffffff">{streak}d</text>

  <line x1="20" y1="150" x2="740" y2="150" stroke="#1e1e22"/>
  <text x="30" y="180" font-family="monospace" font-size="13" fill="#6f6f76">Top Languages (by repo count)</text>
  {lang_rows}

  <text x="20" y="{215 + len(top_langs) * 24}" font-family="monospace" font-size="10" fill="#4a4a50">refreshed daily via GitHub Actions — no third-party server involved</text>
</svg>'''
    return svg


def main():
    user = get_user()
    repos = get_repos()
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)

    lang_count = {}
    for r in repos:
        lang = r.get("language")
        if lang:
            lang_count[lang] = lang_count.get(lang, 0) + 1
    top_langs = sorted(lang_count.items(), key=lambda x: -x[1])[:5]
    if not top_langs:
        top_langs = [("N/A", 1)]

    total_contrib, streak = get_contributions()

    svg = build_svg(
        public_repos=user.get("public_repos", 0),
        followers=user.get("followers", 0),
        total_stars=total_stars,
        total_contrib=total_contrib,
        streak=streak,
        top_langs=top_langs,
    )

    os.makedirs("assets", exist_ok=True)
    with open("assets/stats.svg", "w") as f:
        f.write(svg)
    print("assets/stats.svg written")


if __name__ == "__main__":
    main()
