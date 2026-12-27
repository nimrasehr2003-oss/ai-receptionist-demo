import streamlit as st
from google import genai
from google.genai import types
import json
import os
from datetime import datetime, date
import pandas as pd

# 1. Page Setup
st.set_page_config(page_title="AI Receptionist & Booking System", layout="wide")

# 2. Secret Link Protection
SECRET_TOKEN = "vip2026"
if st.query_params.get("key") != SECRET_TOKEN:
    st.error("🔒 Private Demo: Please use the direct invitation link provided to you.")
    st.stop()

# 3. Load API key safely from Streamlit Cloud Secrets
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

BOOKINGS_FILE = "bookings.json"
ROOM_PRICES = {
    "Classic Double Room": 220,
    "Chelsea Garden Suite": 360
}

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
today_str = date.today().strftime("%Y-%m-%d")

HOTEL_INFO = f"""
You are the friendly, 24/7 AI Receptionist for 'The Kensington Boutique Hotel' in London, UK.
- Classic Double Room: £220 / night (Queen bed, artisan breakfast included, max 2 adults)
- Chelsea Garden Suite: £360 / night (King bed, private terrace, breakfast + Heathrow transfer, max 3 adults)
- Check-in: 3:00 PM | Check-out: 11:00 AM
- Rules: Complimentary gigabit Wi-Fi, valet parking (£30/night), pet-friendly, passport/ID required at check-in.
- Today's Date: {today_str}.
- Goal: Answer guest questions accurately using ONLY the info above. Never allow bookings for dates earlier than {today_str}.
- STRICT BOOKING RULE: NEVER call 'book_room' until the guest has explicitly told you ALL of these details:
  1. Full name (do NOT use 'Guest' or placeholders)
  2. Phone or WhatsApp number (do NOT use 'Pending' or placeholders)
  3. Room type ('Classic Double Room' or 'Chelsea Garden Suite')
  4. Number of rooms (quantity)
  5. Check-in date (YYYY-MM-DD)
  6. Number of nights
- IMPORTANT: If a guest wants to book multiple different room types (e.g., Classic Double Rooms AND Chelsea Garden Suites), call 'book_room' separately for EACH room type!
"""

# 5. Booking Tool with Placeholder Rejection, Multi-Room Support & Past-Date Check
def book_room(guest_name: str, phone: str, room_type: str, quantity: int, check_in_date: str, nights: int) -> str:
    """Books one or more rooms of a specific room type ONLY AFTER the guest explicitly provides all real details.

    Args:
        guest_name: Real full name provided by the guest (never 'Guest' or placeholder).
        phone: Real phone or WhatsApp number provided by the guest (never 'Pending').
        room_type: Either 'Classic Double Room' or 'Chelsea Garden Suite'.
        quantity: Number of rooms of this type being booked (e.g., 1, 2, 3).
        check_in_date: Check-in date in YYYY-MM-DD format.
        nights: Number of nights to stay for this room type.
    """
    invalid_names = {"guest", "user", "unknown", "pending", "none", "n/a", ""}
    if not guest_name or guest_name.strip().lower() in invalid_names:
        return "ERROR: Guest name is missing or a placeholder. Do NOT book yet—ask the guest for their full name first."

    digits_only = "".join(ch for ch in str(phone) if ch.isdigit())
    if len(digits_only) < 7:
        return "ERROR: Valid phone number is missing. Do NOT book yet—ask the guest for their phone or WhatsApp number first."

    try:
        parsed_date = datetime.strptime(check_in_date, "%Y-%m-%d").date()
    except ValueError:
        return "ERROR: Invalid date format. Ask the guest for a valid check-in date in YYYY-MM-DD format."

    if parsed_date < date.today():
        return f"ERROR: Cannot book for {check_in_date} because that date has already passed (today is {date.today()}). Politely inform the guest and ask for a future check-in date."

    if nights < 1 or quantity < 1:
        return "ERROR: Number of rooms and nights must both be at least 1."

    nightly_rate = ROOM_PRICES.get(room_type, 220)
    total_price = nightly_rate * nights * quantity

    record = {
        "Guest Name": guest_name.strip(),
        "Phone": phone.strip(),
        "Room": room_type,
        "Qty": quantity,
        "Check-In": check_in_date,
        "Nights": nights,
        "Total": f"£{total_price}",
        "Status": "Confirmed",
        "Booked At": datetime.now().strftime("%Y-%m-%d %H:%M")
    }
    save_booking(record)
    return f"CONFIRMED: {quantity}x {room_type} booked for {guest_name} ({phone}) starting {check_in_date} for {nights} night(s). Total: £{total_price}."

# 6. Split-Screen UI
st.title("🏨 The Kensington Boutique Hotel — AI Receptionist & Live Desk")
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

        try:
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
        except Exception:
            bot_text = "I'm experiencing a brief connection delay with our booking desk—please send your message once more and I'll assist you right away!"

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

    if st.button("🗑️ Reset Demo Data"):
        if os.path.exists(BOOKINGS_FILE):
            os.remove(BOOKINGS_FILE)
        st.session_state.chat_history = []
        st.rerun()
