import math
from datetime import datetime, date, timedelta
from typing import Dict, Any

import pandas as pd
import streamlit as st

from parking_db import (
    init_db,
    create_parking_record,
    get_active_records,
    get_active_record_by_plate,
    close_parking_record,
    get_occupancy_summary,
    get_occupancy_by_type,
    get_revenue_summary,
    get_records_between,
    search_records_by_plate,
    get_all_slots,
    add_slot,
    update_slot_status,
)


TOTAL_SLOTS = 100
VEHICLE_TYPES = ["Car", "Bike", "Truck", "Other"]

TARIFFS_PER_HOUR: Dict[str, float] = {
    "Car": 50.0,
    "Bike": 20.0,
    "Truck": 80.0,
    "Other": 40.0,
}


def configure_page() -> None:
    st.set_page_config(
        page_title="Parking Management System",
        page_icon="🅿️",
        layout="wide",
        initial_sidebar_state="expanded",
    )


def style_app() -> None:
    st.markdown(
        """
        <style>
        .main {
            background: radial-gradient(circle at top left, #0f172a, #020617);
            color: #f9fafb;
        }
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1200px;
        }
        h1, h2, h3 {
            font-family: system-ui, -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
        }
        .metric-card {
            padding: 1rem 1.2rem;
            border-radius: 1rem;
            background: linear-gradient(135deg, rgba(15,23,42,0.9), rgba(30,64,175,0.65));
            border: 1px solid rgba(148,163,184,0.3);
            box-shadow: 0 18px 45px rgba(15,23,42,0.7);
        }
        .metric-label {
            font-size: 0.85rem;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            color: #9ca3af;
            margin-bottom: 0.35rem;
        }
        .metric-value {
            font-size: 1.8rem;
            font-weight: 650;
        }
        .metric-sub {
            font-size: 0.9rem;
            color: #9ca3af;
        }
        .stDataFrame, .stTable {
            border-radius: 0.75rem;
            overflow: hidden;
        }
        .stButton>button {
            border-radius: 999px;
            padding: 0.5rem 1.5rem;
            font-weight: 600;
            border: 1px solid rgba(148,163,184,0.4);
            background: linear-gradient(135deg, #1d4ed8, #3b82f6);
            color: #f9fafb;
        }
        .stButton>button:hover {
            border-color: rgba(248,250,252,0.8);
            box-shadow: 0 10px 30px rgba(37,99,235,0.8);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_duration_minutes(minutes: float) -> str:
    if minutes < 1:
        return "< 1 min"
    hours, mins = divmod(int(minutes), 60)
    parts = []
    if hours:
        parts.append(f"{hours} hr" + ("s" if hours != 1 else ""))
    if mins:
        parts.append(f"{mins} min")
    return " ".join(parts)


def calculate_fee(vehicle_type: str, check_in: datetime, check_out: datetime) -> float:
    minutes = (check_out - check_in).total_seconds() / 60.0
    hours = max(1, math.ceil(minutes / 60.0))
    rate = TARIFFS_PER_HOUR.get(vehicle_type, TARIFFS_PER_HOUR["Other"])
    return float(hours * rate)


def render_header() -> None:
    left, right = st.columns([0.7, 0.3])
    with left:
        st.markdown(
            """
            <div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:0.25rem;">
              <div style="width:34px;height:34px;border-radius:999px;background:conic-gradient(from 160deg, #22c55e, #3b82f6, #a855f7);display:flex;align-items:center;justify-content:center;color:white;font-weight:800;font-size:0.9rem;">P</div>
              <div>
                <div style="font-size:0.9rem;color:#9ca3af;text-transform:uppercase;letter-spacing:0.18em;">Control Center</div>
                <div style="font-size:2.1rem;font-weight:720;line-height:1.1;">Parking Management System</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div style="color:#9ca3af;font-size:0.95rem;margin-top:0.25rem;">Real‑time occupancy, easy check‑in/out, and revenue insights in one sleek dashboard.</div>',
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            f"""
            <div style="text-align:right;color:#9ca3af;font-size:0.85rem;margin-top:0.5rem;">
              <div>{datetime.now().strftime('%A, %d %B %Y')}</div>
              <div style="font-size:0.8rem;margin-top:0.1rem;">Last refresh: {datetime.now().strftime('%H:%M:%S')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("---")


def page_dashboard() -> None:
    occupancy = get_occupancy_summary(TOTAL_SLOTS)
    rev_today = get_revenue_summary()
    active_records = get_active_records()
    by_type = get_occupancy_by_type()

    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container():
            st.markdown(
                '<div class="metric-card">'
                '<div class="metric-label">Current Occupancy</div>'
                f'<div class="metric-value">{occupancy["active"]}/{occupancy["total"]}</div>'
                f'<div class="metric-sub">Vehicles inside • {occupancy["available"]} free slots</div>'
                "</div>",
                unsafe_allow_html=True,
            )
    with c2:
        utilization = (
            0 if occupancy["total"] == 0 else round(100 * occupancy["active"] / occupancy["total"])
        )
        with st.container():
            st.markdown(
                '<div class="metric-card">'
                '<div class="metric-label">Utilization</div>'
                f'<div class="metric-value">{utilization}%</div>'
                f'<div class="metric-sub">Live capacity usage</div>'
                "</div>",
                unsafe_allow_html=True,
            )
    with c3:
        with st.container():
            st.markdown(
                '<div class="metric-card">'
                '<div class="metric-label">Revenue Today</div>'
                f'<div class="metric-value">₹ {rev_today["total_revenue"]:,.0f}</div>'
                f'<div class="metric-sub">{rev_today["completed"]} completed stays</div>'
                "</div>",
                unsafe_allow_html=True,
            )

    st.markdown("")
    upper, lower = st.columns([1.3, 1])

    with upper:
        st.subheader("Live Vehicles Inside")
        if not active_records:
            st.info("No vehicles currently parked.")
        else:
            rows = []
            now = datetime.now()
            for r in active_records:
                duration_min = (now - datetime.fromisoformat(str(r["check_in"]))).total_seconds() / 60.0
                est_fee = calculate_fee(r["vehicle_type"], datetime.fromisoformat(str(r["check_in"])), now)
                rows.append(
                    {
                        "Plate": r["plate"],
                        "Type": r["vehicle_type"],
                        "Driver": r["driver_name"] or "-",
                        "Slot": r["slot_number"] or "-",
                        "Checked‑in at": datetime.fromisoformat(str(r["check_in"])).strftime(
                            "%d %b %Y, %H:%M"
                        ),
                        "Duration": format_duration_minutes(duration_min),
                        "Est. Fee (₹)": f"{est_fee:,.0f}",
                    }
                )
            df = pd.DataFrame(rows)
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
            )

    with lower:
        st.subheader("Occupancy by Vehicle Type")
        if not by_type:
            st.caption("No active vehicles.")
        else:
            chart_df = pd.DataFrame(
                [{"Vehicle Type": vt, "Count": cnt} for vt, cnt in by_type]
            ).set_index("Vehicle Type")
            st.bar_chart(chart_df, use_container_width=True)

        st.markdown("")
        st.subheader("Quick Search")
        plate_query = st.text_input("Search by plate number", placeholder="e.g. DL01AB1234")
        if plate_query:
            results = search_records_by_plate(plate_query)
            if not results:
                st.warning("No matching records found.")
            else:
                rows = []
                for r in results[:30]:
                    status = r["status"]
                    co = r["check_out"]
                    rows.append(
                        {
                            "Plate": r["plate"],
                            "Type": r["vehicle_type"],
                            "Status": status,
                            "Check‑in": datetime.fromisoformat(str(r["check_in"])).strftime(
                                "%d %b %Y, %H:%M"
                            ),
                            "Check‑out": "-"
                            if co is None
                            else datetime.fromisoformat(str(co)).strftime("%d %b %Y, %H:%M"),
                            "Fee (₹)": "-" if r["fee"] is None else f"{r['fee']:,.0f}",
                        }
                    )
                df = pd.DataFrame(rows)
                st.dataframe(df, use_container_width=True, hide_index=True)


def page_vehicle_entry() -> None:
    st.subheader("Vehicle Entry")
    st.caption("Register a new vehicle entering the parking lot.")

    occupancy = get_occupancy_summary(TOTAL_SLOTS)
    if occupancy["available"] <= 0:
        st.error("Parking is full. No available slots.")

    with st.form("vehicle_entry_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            plate = st.text_input("Vehicle number plate *", placeholder="e.g. MH12AB3456")
            driver_name = st.text_input("Driver name (optional)")
            vehicle_type = st.selectbox("Vehicle type *", VEHICLE_TYPES, index=0)
        with c2:
            slot = st.text_input("Slot number (optional)", placeholder="e.g. B12")
            notes = st.text_area("Notes (optional)", height=80)

        submitted = st.form_submit_button("Check‑in Vehicle")

    if submitted:
        plate_clean = plate.strip().upper()
        if not plate_clean:
            st.warning("Please enter a valid vehicle number plate.")
            return

        existing = get_active_record_by_plate(plate_clean)
        if existing:
            st.error(
                f"Vehicle {plate_clean} is already checked in (since "
                f"{datetime.fromisoformat(str(existing['check_in'])).strftime('%d %b %Y, %H:%M')})."
            )
            return

        if occupancy["available"] <= 0:
            st.error("Cannot check‑in: parking is full.")
            return

        create_parking_record(
            plate=plate_clean,
            vehicle_type=vehicle_type,
            slot_number=slot.strip() or None,
            driver_name=driver_name.strip() or None,
            notes=notes.strip() or None,
        )
        st.success(f"Vehicle {plate_clean} checked‑in successfully.")
        st.balloons()


def page_vehicle_exit() -> None:
    st.subheader("Vehicle Exit")
    st.caption("Close an active parking session and calculate the fee.")

    active = get_active_records()
    if not active:
        st.info("There are no active vehicles inside the parking lot.")
        return

    search = st.text_input("Search by vehicle number", placeholder="e.g. MH12AB3456")
    if search:
        search_clean = search.upper().strip()
        filtered = [r for r in active if search_clean in r["plate"].upper()]
    else:
        filtered = active

    if not filtered:
        st.warning("No active vehicles match this search.")
        return

    plates = [f"{r['plate']} ({r['vehicle_type']})" for r in filtered]
    selected = st.selectbox("Select vehicle to check‑out", plates)

    record = None
    for r in filtered:
        label = f"{r['plate']} ({r['vehicle_type']})"
        if label == selected:
            record = r
            break

    if not record:
        st.error("Could not load selected record.")
        return

    check_in = datetime.fromisoformat(str(record["check_in"]))
    now = datetime.now()
    duration_min = (now - check_in).total_seconds() / 60.0
    est_fee = calculate_fee(record["vehicle_type"], check_in, now)

    st.markdown("#### Summary")
    info_cols = st.columns(4)
    with info_cols[0]:
        st.metric("Plate", record["plate"])
    with info_cols[1]:
        st.metric("Vehicle type", record["vehicle_type"])
    with info_cols[2]:
        st.metric("Duration", format_duration_minutes(duration_min))
    with info_cols[3]:
        st.metric("Exit time", now.strftime("%d %b %Y, %H:%M"))

    extra_cols = st.columns(2)
    with extra_cols[0]:
        st.metric("Estimated fee (₹)", f"{est_fee:,.0f}")
    with extra_cols[1]:
        st.metric("Slot", record["slot_number"] or "-")

    st.markdown("")
    with st.form("exit_form"):
        fee_adjusted = st.number_input(
            "Final fee (₹)",
            min_value=0.0,
            value=float(est_fee),
            step=10.0,
        )
        confirm = st.form_submit_button("Confirm Check‑out")

    if confirm:
        close_parking_record(record_id=int(record["id"]), fee=float(fee_adjusted))
        st.success(
            f"Vehicle {record['plate']} checked‑out successfully. "
            f"Final fee: ₹ {fee_adjusted:,.0f}"
        )


def page_reports() -> None:
    st.subheader("History & Reports")
    st.caption("Filter, analyze, and export historical parking data.")

    today = date.today()
    default_start = today - timedelta(days=7)

    c1, c2, c3 = st.columns([1, 1, 0.7])
    with c1:
        start_date = st.date_input("From", value=default_start)
    with c2:
        end_date = st.date_input("To", value=today)
    with c3:
        status_filter = st.multiselect(
            "Status filter",
            options=["IN", "OUT"],
            default=["OUT", "IN"],
        )

    records = get_records_between(start_date, end_date)
    if status_filter:
        records = [r for r in records if r["status"] in status_filter]

    if not records:
        st.info("No records found for the selected range.")
        return

    rows = []
    total_fee = 0.0
    for r in records:
        co = r["check_out"]
        fee = r["fee"] or 0.0
        total_fee += float(fee)
        rows.append(
            {
                "Vehicle Number": r["plate"],
                "Type": r["vehicle_type"],
                "Driver": r["driver_name"] or "-",
                "Slot Number": r["slot_number"] or "-",
                "Status": r["status"],
                "Entry Time": datetime.fromisoformat(str(r["check_in"])).strftime(
                    "%d %b %Y, %H:%M"
                ),
                "Exit Time": "-"
                if co is None
                else datetime.fromisoformat(str(co)).strftime("%d %b %Y, %H:%M"),
                "Fee Paid (₹)": f"{fee:,.0f}" if fee else "-",
                "Notes": r["notes"] or "",
            }
        )

    df = pd.DataFrame(rows)

    st.markdown("#### Overview")
    oc1, oc2, oc3 = st.columns(3)
    with oc1:
        st.metric("Total records", len(df))
    with oc2:
        st.metric("Completed stays", int((df["Status"] == "OUT").sum()))
    with oc3:
        st.metric("Total revenue (₹)", f"{total_fee:,.0f}")

    st.markdown("#### Detailed Records")
    st.dataframe(df, use_container_width=True, hide_index=True)

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download as CSV",
        data=csv,
        file_name=f"parking-records-{start_date}_to_{end_date}.csv",
        mime="text/csv",
    )


def page_slot_management() -> None:
    st.subheader("Parking Slot Management")
    st.caption("View, add, and update parking slots.")

    slots = get_all_slots()

    st.markdown("#### Add new slot")
    with st.form("add_slot_form", clear_on_submit=True):
        code = st.text_input("Slot code *", placeholder="e.g. A21")
        description = st.text_input("Description (optional)", placeholder="Near entrance, covered, etc.")
        submitted = st.form_submit_button("Add slot")

    if submitted:
        if not code.strip():
            st.warning("Please enter a valid slot code.")
        else:
            ok = add_slot(code.strip(), description.strip() or None)
            if ok:
                st.success(f"Slot {code.strip().upper()} added as AVAILABLE.")
            else:
                st.error("A slot with this code already exists.")

    st.markdown("#### All slots")
    if not slots:
        st.info("No slots defined yet.")
    else:
        rows = []
        for s in slots:
            rows.append(
                {
                    "ID": s["id"],
                    "Code": s["code"],
                    "Status": s["status"],
                    "Description": s["description"] or "",
                }
            )
        df_slots = pd.DataFrame(rows)
        st.dataframe(df_slots, use_container_width=True, hide_index=True)

        st.markdown("#### Update slot status")
        codes = [f"{s['code']} ({s['status']})" for s in slots]
        selected = st.selectbox("Select slot", codes)
        new_status = st.selectbox("New status", ["AVAILABLE", "OCCUPIED", "INACTIVE"])
        if st.button("Update status"):
            target = None
            for s in slots:
                if f"{s['code']} ({s['status']})" == selected:
                    target = s
                    break
            if target is None:
                st.error("Could not find selected slot.")
            else:
                update_slot_status(int(target["id"]), new_status)
                st.success(f"Slot {target['code']} updated to {new_status}.")


def main() -> None:
    configure_page()
    style_app()
    init_db()
    render_header()

    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Page",
        ("Dashboard", "Vehicle Entry", "Vehicle Exit", "History & Reports", "Slot Management"),
        label_visibility="collapsed",
    )

    st.sidebar.markdown("---")
    st.sidebar.subheader("Tariffs (per hour)")
    for vt in VEHICLE_TYPES:
        rate = TARIFFS_PER_HOUR.get(vt, 0.0)
        st.sidebar.caption(f"**{vt}** • ₹ {rate:,.0f}")

    if page == "Dashboard":
        page_dashboard()
    elif page == "Vehicle Entry":
        page_vehicle_entry()
    elif page == "Vehicle Exit":
        page_vehicle_exit()
    elif page == "History & Reports":
        page_reports()
    else:
        page_slot_management()


if __name__ == "__main__":
    main()

