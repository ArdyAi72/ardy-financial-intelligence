# Ardy Financial-News Intelligence — Phase 1

This is a free local Streamlit dashboard that combines:

- GDELT global news search
- Google News RSS search
- Duplicate-title removal
- Event classification
- Preliminary impact scoring
- CSV export

## Windows installation

1. Install Python 3.12 or later from python.org.
2. During installation, select **Add python.exe to PATH**.
3. Install Visual Studio Code and Microsoft's Python extension.
4. Open this project folder in VS Code.
5. Open **Terminal > New Terminal**.
6. Create a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

7. Install the packages:

```powershell
python -m pip install -r requirements.txt
```

8. Launch the platform:

```powershell
python -m streamlit run app.py
```

## Mac installation

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

## Important

This Phase 1 version is an aggregator and rules-based signal detector. It does not yet verify whether every story is accurate or determine whether a security should be bought or sold.

## Planned phases

1. Global news feed
2. Saved company watchlists
3. SEC EDGAR filings and material-event alerts
4. Company/entity extraction and stronger deduplication
5. Investment thesis pages and historical signal tracking
6. Local AI summaries using a free local model
7. Scheduled alerts and daily intelligence brief
