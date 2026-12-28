"""Fill an empty database with demo complaints. Run: python seed_demo.py"""
from datetime import datetime, timedelta

import config
import db

DEMO = [  # hours ago, category, location, description, priority, final status, who
    (30, "Electrical", "Lab 3, Block B", "Two power sockets near the window are not working", "High", "Assigned", "Electrician A"),
    (5, "Plumbing", "2nd floor washroom, Block A", "Water is leaking from the main pipe onto the floor", "Critical", "Open", ""),
    (20, "Wi-Fi / Network", "Library reading hall", "Wi-Fi disconnects every few minutes in the evening", "Medium", "In Progress", "Network team"),
    (50, "Furniture", "Room 204", "Three benches in the last row are broken", "Low", "Open", ""),
    (60, "Lab equipment", "Physics lab", "Projector shows a blue screen after warming up", "Medium", "Resolved", "AV technician"),
    (28, "Cleaning", "Canteen corridor", "Dustbins are overflowing near the entrance", "High", "Resolved", "Housekeeping"),
    (2, "Electrical", "Seminar hall 1", "Ceiling fan makes a loud noise at full speed", "Medium", "Open", ""),
]

if __name__ == "__main__":
    con = db.connect(config.DB_PATH)
    if con.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]:
        raise SystemExit("Database already has complaints. Nothing added.")
    now = datetime.now()
    for hours, cat, loc, text, pri, final, who in DEMO:
        start = now - timedelta(hours=hours)
        cid, _ = db.add_complaint(con, dict(category=cat, location=loc,
                                            description=text, priority=pri), start)
        for i, step in enumerate(["Assigned", "In Progress", "Resolved"], 1):
            if final == "Open":
                break
            db.move(con, cid, step, who if step == "Assigned" else "",
                    start + timedelta(hours=hours * i / 4))
            if step == final:
                break
    with con:  # demo rows are old, so do not announce them as new
        con.execute("DELETE FROM alerts WHERE kind='new'")
    print(f"Added {len(DEMO)} demo complaints.")
