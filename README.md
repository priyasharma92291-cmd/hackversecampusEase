# CampusEase – AI-Powered Smart Campus Assistant

CampusEase is a full-stack, responsive smart campus web application built for students and campus administrators. It combines a **Google Gemini-powered AI Campus Assistant**, **Smart Library Seat Finder**, **Smart Canteen Queue Management**, **Smart Campus Navigation**, and an **Admin Operations Console** in a clean blue-and-white interface.

---

## Features

1. **AI Campus Assistant (`POST /api/ai/chat`)**
   - Integrates securely with **Google Gemini** (`google-genai` SDK, default `gemini-2.5-flash`) on the Flask backend so your `GEMINI_API_KEY` is never exposed to the browser.
   - Injects real-time library seat counts, canteen queue wait times, campus map locations, announcements, and campus rules into Gemini's system prompt.
   - Includes a transparent **Campus Knowledge Fallback** mode so the chatbot remains functional even before an API key is configured.

2. **Smart Library Seat Finder**
   - Tracks **36 seats across 3 zones** (Quiet Study Zone A, Collaborative Pods B, Digital Research Lab C).
   - Displays Total, Available, Occupied, and Maintenance counts.
   - Supports instant seat reservation (1–4 hours), booking codes, and one-click cancellation with immediate availability updates.

3. **Smart Canteen Queue Management**
   - Computes live queue length, crowd level (`Low` / `Moderate` / `Busy`), and estimated waiting time.
   - Lets students browse the categorized menu, customize a cart, place advance orders, get a pickup code, and track status (`Queued → Preparing → Ready → Completed`).

4. **Smart Campus Navigation**
   - Interactive **Vector Campus Map** with clickable buildings and Dijkstra shortest-path walking directions (distance in meters + walk time + turn-by-turn steps).
   - Optional **Google Maps JavaScript API** view when `GOOGLE_MAPS_API_KEY` is provided in `.env`.

5. **Accounts, Profile & Admin Console**
   - Student registration, sign-in, profile editing, and campus announcements/event notifications.
   - Role-protected Admin Dashboard to manage library seats, advance canteen orders, publish/delete announcements, and add campus map locations.

---

## Sample Data vs. Live Data

CampusEase clearly distinguishes seeded demonstration data from live transactions:
- **Sample Data (`◆ Sample`)**: Initial occupied library seats, 3 baseline canteen queue orders, seeded campus locations, and initial announcements.
- **Live Data (`● Live DB`)**: Every new user registration, library reservation/cancellation, canteen pre-order, admin update, and live Google Gemini response is persisted to the database (**SQLite** by default, or **MongoDB** when `MONGO_URI` is configured).

---

## Setup & Running Locally

### 1. Prerequisites
- Python 3.10+

### 2. Install Dependencies
```bash
cd campusease
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and add your keys (optional for quick demo; required for live Gemini / Google Maps / MongoDB):
```bash
cp .env.example .env
```
Edit `.env`:
- `GEMINI_API_KEY`: Get a key from Google AI Studio (`https://aistudio.google.com/apikey`).
- `GOOGLE_MAPS_API_KEY`: Optional Google Maps JS API key.
- `MONGO_URI`: Optional MongoDB connection string (leave blank to use built-in SQLite `campusease.db`).

### 4. Start the Server
```bash
python app.py
```
Open your browser at: **http://127.0.0.1:5000**

---

## Demo Accounts (1-Click Login in UI)
- **Student:** `student@campusease.edu` / `student123`
- **Admin:** `admin@campusease.edu` / `admin123`
