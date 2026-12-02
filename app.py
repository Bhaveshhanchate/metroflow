from flask import Flask, jsonify, render_template
import sqlite3

app = Flask(__name__)

@app.route("/")
def home():
    return render_template("admin.html")

@app.route("/admin")
def admin():
    return render_template("admin.html")

@app.route("/api/crowd")
def crowd_data():
    conn = sqlite3.connect("metroflow.db")
    conn.row_factory = sqlite3.Row

    records = conn.execute("""
        SELECT * FROM crowd_records
        ORDER BY id DESC LIMIT 10
    """).fetchall()

    conn.close()

    data = []

    for record in records:
        item = dict(record)
        item["occupancy"] = round(item["occupancy"], 1)
        data.append(item)

    return jsonify(data)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
