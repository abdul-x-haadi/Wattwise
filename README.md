# WattWise

**Smarter Energy. Lower Bills.** Your household's daily electricity game plan, for K-Electric homes in Karachi.

WattWise answers three questions: when is my power scheduled to go off, what will my bill be, and what should I change first?

| Page | What it does |
| --- | --- |
| Today | Today's power windows, planned jobs, estimated bill and pace in one view |
| Load-shedding | K-Electric's published timings for 651 feeders, with calendar reminders |
| Power planner | Finds times for the pump, washing machine and iron that avoid those windows |
| Bill calculator | Appliances to units to a line-by-line bill estimate |
| Savings advisor | Changes ranked by rupees, worked out from your own appliances |
| Limit guard | Units so far against a 200-unit (or any) limit, with a projection |
| Bill scanner | Gemini reads a bill photo and explains it in English and Roman Urdu |
| Data and sources | Every rate, its source, its date and how far to trust it |

## Run it

On Windows, double-click `start.bat`, or in PowerShell from this folder:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

It opens at http://localhost:8501. Press Ctrl+C in the window to stop it.

On a new computer (Python 3.11 or later), set it up first:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## Turn on the bill scanner

Everything else works without a key. For real scans:

1. Create a key at [Google AI Studio](https://aistudio.google.com/apikey).
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste the key between the quotes.
3. Restart the app. You can also paste a key on the Bill scanner page for one visit.

The model defaults to `gemini-helium`. Set the `GEMINI_MODEL` environment variable to use another.

**Privacy.** You can crop the photo first and see exactly what is sent. Location data is stripped, Gemini is asked to skip personal details and not to store the request, and WattWise never saves the photo. On Google's free tier, content may be used to improve Google's products. A paid key avoids that.

## Put it online (Streamlit Community Cloud)

1. Create an empty repository on GitHub and push this folder to it.
2. At [share.streamlit.io](https://share.streamlit.io), choose **Create app**, pick the repository and set the main file to `app.py`.
3. Under **Advanced settings**, choose a Python version from 3.11 up (built and tested on 3.14).
4. In the same place, add `GEMINI_API_KEY = "your key"` under **Secrets** if you want scanning. Every visitor then uses your quota, so leave it out if you would rather they paste their own.

Online, each visitor's household stays in their own browser session and is never written to the server. On your own computer it is saved in `.wattwise/profile.json`.

## Where the numbers come from

| Data | Source | Date |
| --- | --- | --- |
| Unit rates and fixed charges | S.R.O. 279(I)/2026, Annex-C (K-Electric) | 12 Feb 2026 |
| Fuel adjustment, Rs 2.86 | S.R.O. 2353(I)/2026 | Bills Dec 2026 to Feb 2027 |
| Quarterly adjustment, Rs 1.1948 | S.R.O. 2356(I)/2026 | Bills Dec 2026 to Feb 2027 |
| Electricity duty, GST, income tax, MUCT | K-Electric tariff page and FAQs | Checked 25 Dec 2026 |
| Debt service surcharge, Rs 3.23 | Dawn (press report, can be switched off) | 15 Jan 2026 |
| Load-shedding timings | K-Electric schedule PDF | Applicable from 23 Oct 2026 |

Links are in `data/tariffs.json`, `data/ke_schedule.json` and on the Data and sources page.

**Limits.** Bills are estimates. The schedule is a tentative published plan, not a live outage feed. Appliance wattages are typical starting values. K-Electric alone decides protected status. The scanner has been tested with a stand-in for Gemini, not yet with a live key.

## Keep it up to date

- **Tariffs:** edit `data/tariffs.json`. Rates are never written in code. The fuel and quarterly adjustments switch themselves off after 28 February 2027, with a notice, until you add new ones.
- **Load-shedding:** download the new PDF from [K-Electric's schedule page](https://www.ke.com.pk/customer-services/load-shed-schedule/), then run:

```powershell
.\.venv\Scripts\python.exe scripts\import_ke_schedule.py path\to\schedule.pdf --url https://link-to-the-pdf
```

Two dataset tests then need the new date and row counts.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

They cover the bill arithmetic (against values worked by hand from the S.R.O.), every feeder's timings, the planner, the scanner's error handling, and every page in four household states.

## Layout

```
app.py                 entry point and navigation
data/                  tariffs, K-Electric schedule, appliance presets
wattwise/services/     calculations, no Streamlit code
wattwise/ui/           theme, components, charts, session state
wattwise/views/        one file per page
scripts/               schedule importer
tests/
```

WattWise is an independent project and is not affiliated with K-Electric or NEPRA. For faults and live status use the KE Live app or call 118.
