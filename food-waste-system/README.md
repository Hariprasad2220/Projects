# 🍏 Food Waste Reduction System

A full-stack web app where **donors** track food before it expires and share surplus with **receivers**.

## Tech stack
| Layer    | Technology                              |
|----------|-----------------------------------------|
| Frontend | HTML, CSS, JavaScript (no build step)   |
| Backend  | Python, Flask (REST API)                |
| Database | SQLite (built into Python)              |

## Features
- Register and log in as a donor or receiver; separate admin role
- Hashed passwords, expiring login tokens (24 hours), limit on failed logins
- Inventory: add, edit, delete, search, filter, expiry badges
- Record stock as **used**, **wasted** or **donated**
- Food marketplace with search; expired food is hidden
- Requests: pending → approved → completed (or rejected / cancelled)
- Partial quantities; approved stock is reserved so it cannot be over-booked
- Phone numbers shared between donor and receiver only after approval (admins can see all)
- Donor ratings, in-app notifications
- Dashboard: rule-based recommendations, impact report, category chart
- CSV export, profile and password change, admin user blocking
- Dark theme and mobile-friendly layout

## What to install
1. **Python 3.10 or newer** from https://www.python.org/downloads/
   (Windows: tick **"Add python.exe to PATH"** during installation.)
2. **Visual Studio Code** from https://code.visualstudio.com/

### VS Code extensions
Open the Extensions panel with `Ctrl+Shift+X` (Mac: `Cmd+Shift+X`).

| Extension | ID | Needed? |
|---|---|---|
| Python (Microsoft) | `ms-python.python` | Yes |
| Python Debugger (Microsoft) | `ms-python.debugpy` | Yes, for the F5 key |
| Pylance (Microsoft) | `ms-python.vscode-pylance` | Recommended |

The Python extension usually installs the other two automatically.
**Live Server is not needed.** Do not open `index.html` with it, because Flask serves the page.
No separate database software is needed.

## Run it in VS Code
1. **Extract** the ZIP (do not run it from inside the ZIP).
2. In VS Code: **File → Open Folder** and choose `food-waste-system`
   (the folder that contains `run.py`).
3. Open a terminal: **Terminal → New Terminal**.
4. Create a virtual environment:
   - Windows: `py -m venv .venv`
   - Mac/Linux: `python3 -m venv .venv`
5. Activate it:
   - Windows PowerShell: `.venv\Scripts\Activate.ps1`
   - Windows Command Prompt: `.venv\Scripts\activate.bat`
   - Mac/Linux: `source .venv/bin/activate`

   You should now see `(.venv)` at the start of the terminal line.
6. Select it in VS Code: `Ctrl+Shift+P` → **Python: Select Interpreter** → choose the one with `.venv`.
7. Install Flask (needs internet once):
   `python -m pip install -r requirements.txt`
8. Load the demo data (optional, recommended): `python seed.py`
9. Start the app: `python run.py` (or press **F5**)
10. Open **http://127.0.0.1:5000** in your browser. Stop the app with `Ctrl+C`.

Next time, you only need steps 2, 3, 5, 9 and 10.

## Demo accounts (after `python seed.py`)
Password for all: `Demo@1234`

| Role     | Email             |
|----------|-------------------|
| Donor    | donor@demo.com    |
| Receiver | receiver@demo.com |
| Admin    | admin@demo.com    |

The only way this project creates an admin is through `seed.py`.
These passwords are public, so use them only on your own computer.

## Try the main flow
1. Log in as the **receiver** → **Find Food** → **Request food**.
2. Log out. Log in as the **donor** → **Requests** → **Approve** (phone numbers now appear).
3. After the handover, click **Confirm pickup**. The dashboard shows it as donated.
4. Log in as the receiver again → **Requests** → **Rate donor**.

To use two accounts at once, open the second one in a private/incognito window.

## Run the tests
`python -m unittest -v`

## Project structure
```
food-waste-system/
├── run.py              start the server
├── seed.py             demo data
├── requirements.txt
├── backend/
│   ├── __init__.py     app setup
│   ├── db.py           database helpers
│   ├── schema.sql      tables
│   ├── utils.py        validation and login checks
│   └── routes/         auth, food, requests, dashboard, admin
├── frontend/
│   ├── index.html
│   ├── css/style.css
│   └── js/             app.js, views.js, api.js, ui.js
├── tests/test_api.py
└── .vscode/            run, test and extension settings
```
The database is created at `instance/foodwaste.db`.
To **reset all data**, stop the app, delete the `instance` folder and run `python seed.py`.

## API summary (all paths start with `/api`)
Send `Authorization: Bearer <token>` on every call except register, login and meta.

| Method | Path | Purpose |
|---|---|---|
| GET | /meta | categories and units |
| POST | /auth/register, /auth/login | create account, log in |
| GET | /auth/me | current user |
| PUT | /auth/profile, /auth/password | update account |
| GET | /food/mine, /food/available | inventory, marketplace |
| POST | /food | add food |
| PUT, DELETE | /food/{id} | edit, delete |
| POST | /food/{id}/consume | record used or wasted |
| GET, POST | /requests | list, create |
| POST | /requests/{id}/{approve, reject, cancel, complete, rate} | workflow |
| GET | /dashboard, /export/inventory.csv | reports |
| GET | /notifications | alerts |
| POST | /notifications/read | mark alerts read |
| GET | /admin/users | list users |
| PUT | /admin/users/{id} | block or unblock |

## Troubleshooting
| Problem | Fix |
|---|---|
| `python` is not recognized | Reinstall Python with "Add to PATH", or use `py`, then restart VS Code |
| PowerShell says running scripts is disabled | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again (applies to that terminal only). Or use Command Prompt |
| `No module named flask` | Activate `.venv` and repeat step 7 |
| Port 5000 is in use (common on Mac: AirPlay) | Windows PowerShell: `$env:PORT=5001; python run.py` · Mac/Linux: `PORT=5001 python3 run.py`, then open port 5001 |
| Blank page | Use http://127.0.0.1:5000, not the HTML file or Live Server |

## Limits and next steps
This is built to run locally (college project or demo). Before putting it online:
use a production server (not Flask's built-in one) with HTTPS, remove the demo accounts,
and add email or phone verification and password reset. Notifications are in-app only
(no SMS or email), and the failed-login limit resets when the server restarts.
"AI" recommendations are not used: the tips come from simple expiry and request rules.
