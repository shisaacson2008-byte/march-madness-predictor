# 🏀 March Madness Predictor

A Python + Streamlit analytics app for NCAA Tournament bracket research and win probability analysis. Built for **educational use only** — this is not a gambling tool.

---

## What It Does

- **Win Probability Predictions** — Enter any two teams and get a detailed probability breakdown
- **KenPom-Style Efficiency Analysis** — Uses Barttorvik T-Rank ratings (free) or your own KenPom CSV
- **Trend Engine** — Analyzes last 5 and last 10 game performance
- **Matchup Edge Detection** — Identifies offense vs. defense mismatches and tempo clashes
- **Full Bracket Simulator** — Simulates all 63 tournament games at once
- **Upset Alerts** — Flags games where the higher seed has a real shot
- **Paper Prediction Tracker** — Save and track your bracket picks
- **Data Freshness Indicators** — Always shows how old each data source is
- **Transparent Model** — Every weight and contributing factor is visible

---

## Project Structure

```
march_madness/
├── app.py                        # Streamlit entry point — run this
├── config.py                     # All settings in one place
├── requirements.txt              # Python dependencies
├── .env.example                  # Copy to .env and fill in values
│
├── data_sources/
│   ├── espn.py                   # ESPN free API (no key needed)
│   └── barttorvik.py             # Free KenPom-style efficiency data
│
├── adapters/
│   └── kenpom_adapter.py         # Optional: import your KenPom CSV
│
├── models/
│   ├── predictor.py              # Core win probability model
│   └── bracket.py                # Full bracket simulator
│
├── features/
│   └── trend_engine.py           # Recent form & matchup edge analysis
│
├── database/
│   └── db.py                     # SQLite caching & freshness tracking
│
├── utils/
│   └── logger.py                 # App-wide logging
│
├── pages/
│   ├── home.py                   # Data refresh dashboard
│   ├── matchup.py                # Matchup predictor UI
│   ├── comparison.py             # Team comparison radar chart
│   ├── bracket_page.py           # Bracket simulator UI
│   ├── tracker.py                # Paper prediction tracker
│   └── settings.py               # Model weight settings
│
├── data/                         # SQLite database lives here (auto-created)
└── logs/                         # Log files live here (auto-created)
```

---

## Setup Instructions

### Step 1 — Clone or download the project

```bash
# If you have git:
git clone <your-repo-url>
cd march_madness

# Or just unzip the folder and cd into it
```

### Step 2 — Create a Python virtual environment (recommended)

```bash
# Create the environment
python -m venv venv

# Activate it:
# On Mac/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Set up your environment file

```bash
# Copy the example file
cp .env.example .env

# Open .env in any text editor and review the settings
# Most defaults work fine — no changes needed to get started
```

### Step 5 — Run the app

```bash
streamlit run app.py
```

Your browser should open automatically at `http://localhost:8501`.

### Step 6 — Load data

1. Click **🏠 Home** in the sidebar
2. Click **🚀 Refresh All Data**
3. Wait ~10 seconds for Barttorvik ratings to load
4. You're ready to predict!

---

## Optional: Add KenPom Data (Better Accuracy)

KenPom ($20/year at [kenpom.com](https://kenpom.com)) provides the gold-standard efficiency ratings for college basketball. If you have a subscription:

1. Log in at kenpom.com
2. Go to the main ratings table
3. Click **Export to CSV**
4. Save the file as `kenpom.csv` in the project root folder
5. Add this line to your `.env` file:
   ```
   KENPOM_CSV_PATH=kenpom.csv
   ```
6. Restart the app
7. Go to **Home** and click **Import KenPom CSV**

The model will automatically prefer KenPom data over Barttorvik when both are available.

---

## How the Prediction Model Works

The model uses a **transparent weighted score** approach:

| Factor | Default Weight | What It Measures |
|--------|---------------|-----------------|
| Adjusted Efficiency Margin | 35% | KenPom-style net rating (AdjO - AdjD) |
| Recent Form (Last 5 games) | 20% | Wins, losses, point differential |
| Recent Form (Last 10 games) | 15% | Medium-term trend |
| Matchup Edge | 15% | Team A's offense vs Team B's defense |
| Opponent Quality | 10% | Seed and win percentage |
| Injury Factor | 5% | Player availability penalty |

The weighted composite score is converted to a win probability using a logistic function.

**All weights are adjustable in the ⚙️ Settings page.**

---

## Data Sources

| Source | Cost | What We Get |
|--------|------|------------|
| [Barttorvik.com](https://barttorvik.com) | Free | T-Rank efficiency ratings (KenPom alternative) |
| [ESPN Unofficial API](https://site.api.espn.com) | Free | Team records, schedules, rankings |
| KenPom CSV (optional) | $20/yr | Official KenPom ratings |

---

## Disclaimer

> **This tool is for educational and bracket research purposes only.**
> It is not designed for, and should not be used for, sports betting or gambling.
> All predictions carry significant uncertainty. March Madness is famously unpredictable —
> that's what makes it great. Use this as one data point among many, never as a guarantee.

---

## Troubleshooting

**"No efficiency data loaded"**
→ Go to Home and click Refresh All Data. You need an internet connection.

**Team name not found**
→ Try the full official name (e.g. "Connecticut" not "UConn", or vice versa).
   Barttorvik uses specific naming conventions. Check [barttorvik.com](https://barttorvik.com) for exact names.

**Streamlit not found**
→ Make sure your virtual environment is activated and you ran `pip install -r requirements.txt`.

**Database errors**
→ Delete the `data/march_madness.db` file and restart the app. It will be recreated automatically.

---

## Tech Stack

- **Python 3.10+**
- **Streamlit** — UI framework
- **SQLite** — local data caching
- **Plotly** — interactive charts
- **Requests** — API calls
- **BeautifulSoup4** — HTML parsing fallback
- **scikit-learn** — preprocessing utilities
- **python-dotenv** — environment variable management
"# -march-madness-predictor" 
