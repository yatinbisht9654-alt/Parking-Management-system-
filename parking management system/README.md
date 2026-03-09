# Parking Management System (Streamlit)

This is a simple **Parking Management System** built with **Python**, **Streamlit**, and **SQLite**. It lets you:

- Track vehicle **check‑in / check‑out**
- See **live occupancy** and **available slots**
- Calculate **parking fees automatically** by vehicle type
- View **history and revenue reports** and download them as CSV

## 1. Setup

1. **Create & activate a virtual environment** (recommended):

```bash
cd "parking management system"
python -m venv .venv
.venv\\Scripts\\activate
```

2. **Install dependencies**:

```bash
pip install -r requirements.txt
```

## 2. Run the app

From the project folder:

```bash
streamlit run app.py
```

Then open the URL shown in the terminal (usually `http://localhost:8501`) in your browser.

## 3. Features

- **Dashboard**
  - Live occupancy and utilization
  - Revenue for today
  - Active vehicles list
  - Quick plate search

- **Vehicle Entry**
  - Register a new vehicle with number plate, type, slot, and notes
  - Prevent duplicate active entries for the same plate

- **Vehicle Exit**
  - Select an active vehicle to check‑out
  - Auto‑calculate fee based on duration and vehicle type
  - Allow manual adjustment of final fee

- **History & Reports**
  - Filter by date range and status
  - See total revenue and counts
  - Export records as CSV

## 4. Configuration

You can change:

- Total number of slots via `TOTAL_SLOTS` in `app.py`
- Per‑hour tariffs for each vehicle type via `TARIFFS_PER_HOUR` in `app.py`

The app stores data in a local `parking.db` SQLite file in the project directory.

