# app.py
import os
import json
from datetime import datetime, timezone, timedelta

import requests
from flask import Flask, render_template, jsonify
from elasticsearch import Elasticsearch, NotFoundError

# Configuration
ES_URL = os.getenv("ES_URL", "http://10.12.170.75:9200")   # your ES URL
ES_INDEX = os.getenv("ES_INDEX", "logstash-*")
COWRIE_LAST_N = int(os.getenv("COWRIE_LAST_N", "100"))
ES_LAST_N = int(os.getenv("ES_LAST_N", "50"))

# VM2 Cowrie JSON over HTTP ( tukar jugak ip ni 
VM2_COWRIE_URL = os.getenv("VM2_COWRIE_URL", "http://10.113.40.88:8081/cowrie.json")

# Malaysia timezone
MYT = timezone(timedelta(hours=8))

app = Flask(__name__, static_folder="static", template_folder="templates")
es = Elasticsearch(ES_URL, request_timeout=30)


def to_myt(iso_ts: str):
    """
    Convert ISO timestamp (e.g., 2025-11-12T17:16:40.605699Z) to MYT string.
    """
    if not iso_ts:
        return ""
    try:
        if iso_ts.endswith("Z"):
            dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        else:
            dt = datetime.fromisoformat(iso_ts)
    except Exception:
        try:
            dt = datetime.fromisoformat(iso_ts.split(".")[0])
            dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            return iso_ts
    return dt.astimezone(MYT).strftime("%Y-%m-%d %H:%M:%S")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/cowrie")
def api_cowrie():
    logs = []
    try:
        # Fetch JSON from VM2 over HTTP
        r = requests.get(VM2_COWRIE_URL, timeout=5)
        r.raise_for_status()
        data = r.json()

        for obj in data[-COWRIE_LAST_N:][::-1]:  # newest first
            ts = obj.get("timestamp") or obj.get("time") or ""
            obj["_time_myt"] = to_myt(ts)
            obj["_src"] = f"{obj.get('src_ip','')}{':' + str(obj.get('src_port')) if obj.get('src_port') else ''}"
            obj["_dst"] = f"{obj.get('dst_ip','')}{':' + str(obj.get('dst_port')) if obj.get('dst_port') else ''}"
            if obj.get("eventid","").startswith("cowrie.login"):
                obj["_username"] = obj.get("username","")
                obj["_password"] = obj.get("password","")
            logs.append(obj)

    except Exception as e:
        return jsonify({"error": "failed to fetch cowrie.json from VM2", "detail": str(e)}), 500

    return jsonify(logs)


@app.route("/api/es_latest")
def api_es_latest():
    try:
        body = {
            "query": {"match_all": {}},
            "sort": [{"@timestamp": {"order": "desc"}}],
            "size": ES_LAST_N
        }
        res = es.search(index=ES_INDEX, body=body)
        hits = []
        for hit in res.get("hits", {}).get("hits", []):
            src = hit.get("_source", {})
            ts = src.get("@timestamp") or src.get("timestamp") or ""
            src["_time_myt"] = to_myt(ts)
            hits.append(src)
        return jsonify(hits)
    except NotFoundError:
        return jsonify({"error": "index not found", "index": ES_INDEX}), 404
    except Exception as e:
        return jsonify({"error": "elasticsearch error", "detail": str(e)}), 500


if __name__ == "__main__":
    # dev server; for production use systemd/uwsgi/gunicorn
    app.run(host="0.0.0.0", port=5062, ssl_context=('cert.pem', 'key.pem'))
