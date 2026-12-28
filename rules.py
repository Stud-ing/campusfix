"""Business rules. No database or network code, so they are easy to test."""
from datetime import timedelta

CATEGORIES = ["Electrical", "Plumbing", "Furniture", "Wi-Fi / Network",
              "Lab equipment", "Cleaning", "Other"]

# Hours allowed to resolve a complaint of each priority.
SLA_HOURS = {"Critical": 4, "High": 24, "Medium": 72, "Low": 168}

# Allowed status changes. Anything else is refused.
TRANSITIONS = {
    "Open": ["Assigned"],
    "Assigned": ["In Progress"],
    "In Progress": ["Resolved"],
    "Resolved": [],
}


def due_at(created_at, priority):
    """Deadline = time of report + hours allowed for the priority."""
    return created_at + timedelta(hours=SLA_HOURS[priority])


def is_overdue(due, now, status):
    """Overdue only when the deadline has passed. Exactly on time is not late."""
    return status != "Resolved" and now > due


def can_move(old, new):
    return new in TRANSITIONS.get(old, [])


def validate(form):
    """Return (clean values, list of error messages) for a new complaint."""
    data = {k: (form.get(k) or "").strip()
            for k in ("category", "location", "description", "priority")}
    errors = []
    if data["category"] not in CATEGORIES:
        errors.append("Category: choose one from the list.")
    if data["priority"] not in SLA_HOURS:
        errors.append("Priority: choose one from the list.")
    if not 3 <= len(data["location"]) <= 80:
        errors.append("Location: enter 3 to 80 characters.")
    if not 10 <= len(data["description"]) <= 500:
        errors.append("Description: enter 10 to 500 characters.")
    return data, errors
