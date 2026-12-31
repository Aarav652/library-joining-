import os
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import pytz
import streamlit as st
from fpdf import FPDF

@st.cache_resource
def get_worksheet():
    scopes = [
        "".join(["https://", "www.", "googleapis.com", "/auth/spreadsheets"]),
        "".join(["https://", "www.", "googleapis.com", "/auth/drive"]),
    ]

    try:
        if "gcp_service_account" in st.secrets:
            creds_dict = dict(st.secrets["gcp_service_account"])
            creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
            creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        else:
            raise FileNotFoundError
    except Exception:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        cred_path = os.path.join(base_dir, "credentials.json")
        creds = Credentials.from_service_account_file(cred_path, scopes=scopes)

    client = gspread.authorize(creds)
    sheet = client.open("library joining detail").sheet1
    return sheet




work_sheet = get_worksheet()
ist = pytz.timezone("Asia/Kolkata")
now = datetime.now(ist)
today_date = now.date()

# Check fee due dates against today's date (tracks exact row number)
def check_fee_notifications(sheet, current_date):
    all_rows = sheet.get_all_values()
    if len(all_rows) <= 1:
        return [], []

    due_today = []
    overdue = []

    # enumerate(..., start=2) gives the exact 1-based row index in Google Sheets
    for row_idx, row in enumerate(all_rows[1:], start=2):
        if len(row) >= 4 and row[0].strip() and row[3].strip():
            student_info = {
                "row_idx": row_idx,
                "name": row[0].strip(),
                "joining_date": row[1].strip(),
                "months_paid": row[2].strip(),
                "due_date": row[3].strip(),
            }
            try:
                due_date = datetime.strptime(student_info["due_date"], "%Y-%m-%d").date()
                if due_date == current_date:
                    due_today.append(student_info)
                elif due_date < current_date:
                    overdue.append(student_info)
            except ValueError:
                continue

    return due_today, overdue

# PDF Conversion Function
def convert_sheet_to_pdf(sheet):
    all_rows = sheet.get_all_values()
    if not all_rows:
        return None

    headers = all_rows[0]
    records = all_rows[1:]

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Library Joining & Fee Details", ln=True, align="C")
    pdf.ln(5)

    col_width = 277 / len(headers)
    pdf.set_font("Helvetica", "B", 10)
    for col_name in headers:
        pdf.cell(col_width, 10, str(col_name), border=1, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 10)
    if not records:
        pdf.cell(277, 10, "No student records found.", border=1, align="C")
        pdf.ln()
    else:
        for row in records:
            padded = (row + [""] * len(headers))[:len(headers)]
            for value in padded:
                pdf.cell(col_width, 10, str(value), border=1, align="C")
            pdf.ln()

    output = pdf.output(dest="S")
    return bytes(output) if isinstance(output, bytearray) else output.encode("latin-1")

# --- Student Registration Form ---
st.title("📚 Library Joining & Fee Register")

with st.form('seat_entry_form', clear_on_submit=True):
    student_name = st.text_input('Student Name: ')
    joining_date = st.date_input('Enter joining date:')
    fee_paid_for_months = st.number_input('Enter fee paid for months:', min_value=1, step=1)
    submit_fee_again = st.date_input('Enter the date of re-submitting the fee:')
    submitted = st.form_submit_button('Submit Record', type='primary')

if submitted:
    if not student_name.strip() or not joining_date or not fee_paid_for_months or not submit_fee_again:
        st.error('Please enter the details:')
    else:
        work_sheet.append_row([student_name.strip(), str(joining_date), int(fee_paid_for_months), str(submit_fee_again)])
        st.success(f"Saved! {student_name.strip()}'s joining details recorded.")

# --- Owner Section: Fee Alerts & PDF Download ---
st.title("🔒 Owner Dashboard & PDF Download")
owner_password = 'raushan'
enter_password = st.text_input('Enter owner password:', type='password')

if enter_password == owner_password:
    due_today_list, overdue_list = check_fee_notifications(work_sheet, today_date)

    st.subheader("🔔 Student Fee Notifications")
    if not due_today_list and not overdue_list:
        st.info("No active fee notifications.")
    else:
        for s in due_today_list:
            st.warning(
                f"**⚠️ FEE DUE TODAY ({s['due_date']})**\n\n"
                f"* **Student Name:** {s['name']}\n"
                f"* **Joining Date:** {s['joining_date']}\n"
                f"* **Fee Paid For:** {s['months_paid']} month(s)\n"
                f"* **Re-Submit Date:** {s['due_date']}"
            )
            if st.button("🗑️ Remove (Paid)", key=f"rem_due_{s['row_idx']}", use_container_width=True):
                work_sheet.delete_rows(s["row_idx"])
                st.rerun()

        for s in overdue_list:
            st.error(
                f"**🚨 FEE OVERDUE (Due on {s['due_date']})**\n\n"
                f"* **Student Name:** {s['name']}\n"
                f"* **Joining Date:** {s['joining_date']}\n"
                f"* **Fee Paid For:** {s['months_paid']} month(s)\n"
                f"* **Re-Submit Date:** {s['due_date']}"
            )
            if st.button("🗑️ Remove (Paid)", key=f"rem_ov_{s['row_idx']}", use_container_width=True):
                work_sheet.delete_rows(s["row_idx"])
                st.rerun()

    pdf = convert_sheet_to_pdf(work_sheet)
    if pdf:
        st.download_button(
            label="📥 Download Joining & Fee PDF",
            data=pdf,
            file_name=f"Library_Joining_Details_{now.strftime('%Y-%m-%d')}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
elif enter_password:
    st.error("Wrong password.")
