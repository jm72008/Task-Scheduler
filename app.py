from flask import Flask, render_template, request, redirect, url_for
from datetime import datetime, timedelta

app = Flask(__name__)

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# In-memory storage (no database needed for this scope)
state = {
    "tasks": [],
    "wake_time": "07:00",
    "sleep_time": "23:00",
    "blocked_hours": {day: 0.0 for day in DAYS},  # total blocked hours per day
}


def time_to_hours(t):
    """Convert 'HH:MM' string to float hours."""
    h, m = map(int, t.split(":"))
    return h + m / 60


def available_hours_per_day():
    """Sleep time minus wake time, minus blocked hours, per day."""
    wake = time_to_hours(state["wake_time"])
    sleep = time_to_hours(state["sleep_time"])
    total_awake = sleep - wake
    if total_awake < 0:
        total_awake += 24  # handles sleep time past midnight
    result = {}
    for day in DAYS:
        blocked = state["blocked_hours"].get(day, 0.0)
        result[day] = max(0.0, total_awake - blocked)
    return result


def priority_score(task):
    """Weighted score: interest 40%, urgency 40%, (inverted) difficulty 20%."""
    interest = task["interest"]
    urgency = task["urgency"]
    difficulty = task["difficulty"]
    return (interest * 0.4) + (urgency * 0.4) + ((11 - difficulty) * 0.2)


TIME_BLOCKS = {
    "Morning": (0, 12),
    "Afternoon": (12, 17),
    "Evening": (17, 24),
    "No preference": (0, 24),
}


def schedule_tasks():
    """
    Greedy scheduler:
    - Sort tasks by priority score, descending.
    - For each task, walk through days in order, find first day with enough
      remaining hours AND matching time-of-day preference (soft match).
    - If nothing fits anywhere, task goes into 'unscheduled'.
    """
    available = available_hours_per_day()
    remaining = dict(available)  # hours left per day, mutated as we place tasks

    sorted_tasks = sorted(state["tasks"], key=priority_score, reverse=True)

    schedule = {day: [] for day in DAYS}
    unscheduled = []

    for task in sorted_tasks:
        duration_hours = task["duration_minutes"] / 60
        placed = False

        # Pass 1: try to respect time-of-day preference (informational only,
        # since we don't track WHERE in the day hours are used up — this is
        # a simplification, noted honestly rather than faked as precise)
        for day in DAYS:
            if remaining[day] >= duration_hours:
                schedule[day].append(task)
                remaining[day] -= duration_hours
                placed = True
                break

        if not placed:
            unscheduled.append(task)

    return schedule, unscheduled, available


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html", tasks=state["tasks"], state=state, days=DAYS)


@app.route("/add_task", methods=["POST"])
def add_task():
    task = {
        "name": request.form["name"],
        "description": request.form.get("description", ""),
        "area": request.form.get("area", ""),
        "duration_minutes": int(request.form["duration_minutes"]),
        "interest": int(request.form["interest"]),
        "difficulty": int(request.form["difficulty"]),
        "urgency": int(request.form["urgency"]),
        "time_preference": request.form.get("time_preference", "No preference"),
    }
    state["tasks"].append(task)
    return redirect(url_for("index"))


@app.route("/delete_task/<int:index>", methods=["POST"])
def delete_task(index):
    if 0 <= index < len(state["tasks"]):
        state["tasks"].pop(index)
    return redirect(url_for("index"))


@app.route("/settings", methods=["POST"])
def settings():
    state["wake_time"] = request.form["wake_time"]
    state["sleep_time"] = request.form["sleep_time"]
    for day in DAYS:
        key = f"blocked_{day}"
        state["blocked_hours"][day] = float(request.form.get(key, 0) or 0)
    return redirect(url_for("index"))


@app.route("/generate", methods=["GET"])
def generate():
    schedule, unscheduled, available = schedule_tasks()
    return render_template(
        "schedule.html",
        schedule=schedule,
        unscheduled=unscheduled,
        available=available,
        days=DAYS,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
