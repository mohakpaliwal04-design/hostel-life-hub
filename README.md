# Hostel & Daily Student Life Hub

A local full-stack web app built with **FastAPI + SQLite + HTML/CSS/JS** combining three everyday campus & hostel tools:

1. **Hostel Mess & Canteen Feedback / Menu Board** — Daily & weekly mess menu, 1–5 star meal quality voting, student issue reporting with "Me too" upvotes, and an Admin View that ranks recurring complaints and lets committee members edit menu slots or resolve issues.
2. **Roommate / Flat Expense Splitter** — Track shared hostel/PG expenses (groceries, Wi-Fi, late-night food orders), split evenly or item-by-item, view net balances, and get a simplified "Who Owes Whom" settlement plan with one-click Settle Up.
3. **Campus Lost & Found Board** — Post lost or found items with photo uploads, locations, and contact details, filter/search posts, and toggle items as claimed/reopened.

## Run Locally

```powershell
C:\Users\hp\AppData\Local\Python\pythoncore-3.14-64\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Then open **http://127.0.0.1:8000** in your browser.
