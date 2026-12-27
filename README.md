# Zippto Night Owl
Are late-night orders making or losing money? Night orders lose Rs 21.52 each after night store cost.

- `analysis.py`: cleaning (pandas), the 12 questions (SQL on SQLite), experiment tests
- `report.py`: builds `report.pdf` (CFO memo on page 1)
- `app.py`: Streamlit dashboard, reads `data/orders_clean.csv.gz`

Run: `pip install -r requirements-analysis.txt && python analysis.py && python report.py`
Dashboard: `pip install -r requirements.txt && streamlit run app.py`
