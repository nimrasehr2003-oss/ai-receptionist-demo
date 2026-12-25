import streamlit as st
from google import genai
from google.genai import types
import json
import os
from datetime import datetime
import pandas as pd

# 1. Page Setup (Must be the very first Streamlit command!)
st.set_page_config(page_title="AI Receptionist & Booking System", layout="wide")

# 2. Secret Link Protection
SECRET_TOKEN = "vip2026"
if st.query_params.get("key") != SECRET_TOKEN:
    st.error("🔒 Private Demo: Please use the direct invitation link provided to you.")
    st.stop()

# 3. Load API key safely from Streamlit Cloud Secrets (DO NOT paste your key here!)
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

BOOKINGS_FILE = "bookings.json"

def load_bookings():
    if not os.path.exists(BOOKINGS_FILE):
        return []
    with open(BOOKINGS_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []

def save_booking(record):
    bookings = load_bookings()
    bookings.append(record)
    with open(BOOKINGS_FILE, "w") as f:
        json.dump(bookings, f, indent=2)

# 4. Business Knowledge Base
HOTEL_INFO = """
You are the friendly, 24/7 AI Receptionist for 'Margalla View Boutique Lodge' in Islamabad.
- Standard Room: PKR 12,000 / night (Queen bed, breakfast included, max 2 adults)
- Deluxe Suite: PKR 18,000 / night (King bed, mountain view, breakfast + airport pickup, max 3 adults)
- Check-in: 2:00 PM | Check-out: 12:00 PM
- Rules: Free high-speed Wi-Fi, free parking, family-friendly, CNIC/Passport required at check-in.
- Today's Date: December 25, 2026.
- Goal: Answer guest questions accurately using ONLY the info above. If they want to book, ask for their full name, phone number, room type ('Standard Room' or 'Deluxe Suite'), check-in date (YYYY-MM-DD), and number of nights, then call 'book_room'.
"""

# 5. Booking Tool
def book_room(guest_name: str, phone: str, room_type: str, check_in_date: str, nights: int) -> str:
    """Books a hotel room once the guest provides name, phone, room type, check-in date, and nights.

    Args:
        guest_name: Full name of the guest.
        phone: Guest's contact phone or WhatsApp number.
        room_type: Either 'Standard Room' or 'Deluxe Suite'.
        check_in_date: Check-in date in YYYY-MM-DD format.
        nights: Number of nights to stay.
    """
    record = {
        "Guest Name": guest_name,
        "Phone": phone,
        "Room": room_type,
        "Check-In": check_in_date,
        "Nights": nights,
        "Status": "Confirmed",
        "Booked At": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    save_booking(record)
    return f"CONFIRMED: {room_type} booked for {guest_name} ({phone}) starting {check_in_date} for {nights} night(s)."

# 6. Split-Screen UI
st.title("🏨 Margalla View Lodge — AI Receptionist & Live Desk")
col1, col2 = st.columns([1.1, 1])

with col1:
    st.subheader("💬 Customer Chat (Website / WhatsApp)")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    chat_container = st.container(height=420)
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.write(msg["content"])

    if user_input := st.chat_input("Ask about rooms, rates, or book a stay..."):
        st.session_state.chat_history.append({"role": "user", "content": user_input})
        with chat_container:
            with st.chat_message("user"):
                st.write(user_input)

        contents = [
            types.Content(
                role="user" if m["role"] == "user" else "model",
                parts=[types.Part.from_text(text=m["content"])]
            )
            for m in st.session_state.chat_history
        ]

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=HOTEL_INFO,
                tools=[book_room],
                temperature=0.3,
            ),
        )

        bot_text = response.text
        st.session_state.chat_history.append({"role": "assistant", "content": bot_text})
        st.rerun()

with col2:
    st.subheader("📊 Owner's Live Booking Dashboard")
    bookings = load_bookings()
    if bookings:
        df = pd.DataFrame(bookings)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.success(f"Total Confirmed Bookings: {len(bookings)}")
    else:
        st.info("No bookings yet. Chat on the left to test a live booking!")
