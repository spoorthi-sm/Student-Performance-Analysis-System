STUDENT PERFORMANCE ANALYSIS SYSTEM - QUICK START

1. Install Python 3.10 or newer.
2. Extract this folder.
3. Open a terminal in this folder.
4. (Optional but recommended) Create a virtual environment:
   python -m venv venv
   venv\Scripts\activate        (Windows PowerShell)
5. Install dependencies:
   pip install -r requirements.txt
6. Run:
   python app.py
7. Open the local address shown in the terminal (usually http://127.0.0.1:5000).

DEMO LOGIN
Username: admin
Password: admin123

FEATURES
- Login/logout (simple local demo authentication)
- Add and manage students
- Enter/update subject marks
- Automatic totals and percentages
- Performance categories
- Dashboard with subject averages
- Individual reports and print option

IMPORTANT
- This is a beginner-friendly local prototype for a Skill Lab project, not a production-ready system.
- Change the demo secret and login before any public deployment.
- The database file students.db is created automatically on first run.
- Performance bands are illustrative: >=85 Excellent, >=70 Good, >=50 Average, below 50 Needs Improvement.
