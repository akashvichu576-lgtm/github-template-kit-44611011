import ipaddress
import json
import re

import pandas as pd

COLUMNS = "timestamp service level status_code response_ms message".split()
SECRET = re.compile(r"""(?ix)
    (?:bearer\s+|(?:api[_-]?key|access[_-]?token|token|password|secret)["']?\s*[:=]\s*["']?)[^\s,;"'}]+
    |(?:gsk_|sk-|ghp_|xox[baprs]-)[\w-]+
    |eyJ[\w-]+\.[\w-]+\.[\w-]+
""")
EMAIL = re.compile(r"[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}")
ADDRESS = re.compile(r"(?<![\w:])(?:[\da-fA-F]*:[\da-fA-F:.]+|(?:\d{1,3}\.){3}\d{1,3})(?![\w:])")


def mask(value):
    value, secrets = SECRET.subn("[SECRET]", value)
    value, emails = EMAIL.subn("[EMAIL]", value)
    ips = 0

    def replace(match):
        nonlocal ips
        candidate = match[0].rstrip(".")
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            return match[0]
        ips += 1
        return "[IP]" + match[0][len(candidate):]

    return " ".join(ADDRESS.sub(replace, value).split()), secrets + emails + ips


def select_records(
    df,
    start,
    end,
    services,
    query="",
    response_ms_range=None,
    status_code_range=None,
):
    start = pd.Timestamp(start)
    end = pd.Timestamp(end)
    if start.tzinfo is not None:
        start = start.tz_convert("UTC").tz_localize(None)
    if end.tzinfo is not None:
        end = end.tz_convert("UTC").tz_localize(None)
    timestamps = df.timestamp.dt.tz_convert("UTC").dt.tz_localize(None)
    selected = timestamps.between(start, end, inclusive="both") & df.service.isin(services)
    if response_ms_range is not None:
        selected &= df.response_ms.between(*response_ms_range, inclusive="both")
    if status_code_range is not None:
        selected &= df.status_code.between(*status_code_range, inclusive="both")
    if query:
        searchable = df[COLUMNS].astype(str).agg(" ".join, axis=1)
        selected &= searchable.str.contains(query, case=False, regex=False, na=False)
    return df.loc[selected].copy()


def summarize(df, history=None):
    timeline = df.groupby(["service", "window"], as_index=False).agg(errors=("error", "sum"))
    previous_source = df if history is None else pd.concat([df, history], ignore_index=True)
    previous = previous_source.groupby(["service", "window"], as_index=False).agg(
        previous=("error", "sum"))
    previous["window"] += pd.Timedelta(minutes=15)
    timeline = timeline.merge(previous, how="left", on=["service", "window"]).fillna({"previous": 0})
    timeline["spike"] = (timeline.errors >= 5) & (timeline.errors >= 2 * timeline.previous)
    errors = df[df.error].copy()
    errors["signature"] = errors.message.str.lower().str.replace(r"\b\d+\b", "#", regex=True)
    groups = (errors.groupby(["service", "signature"], as_index=False)
              .agg(events=("level", "size"), start=("timestamp", "min"), end=("timestamp", "max"),
                   mean_ms=("response_ms", "mean"), sample=("message", "first")))
    return timeline, groups


def analyze(source):
    df = pd.read_csv(source, keep_default_na=False)
    missing = sorted(set(COLUMNS) - set(df))
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    if df.empty:
        raise ValueError("The CSV contains no records.")
    df = df[COLUMNS].copy()
    df["timestamp"] = pd.to_datetime(df.timestamp, utc=True, errors="coerce", format="mixed")
    df["level"] = df.level.astype(str).str.upper().str.strip()
    for col in ["service", "message"]:
        df[col] = df[col].astype(str).str.strip()
    for col in ["status_code", "response_ms"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    valid = (df.timestamp.notna() & df.level.isin(["INFO", "WARN", "ERROR"])
             & df.service.ne("") & df.message.ne("") & df.status_code.isin(range(100, 600))
             & df.response_ms.between(0, float("inf"), inclusive="left"))
    if not valid.all():
        raise ValueError(f"Invalid fields in {int((~valid).sum())} record(s). Check timestamps, levels, text, HTTP codes and latency.")
    masked = df.message.map(mask)
    df["message"] = masked.str[0]
    services = df.service.map(mask)
    df["service"] = services.str[0]
    masked_count = int(masked.str[1].sum() + services.str[1].sum())
    df["window"] = df.timestamp.dt.floor("15min")
    df["error"] = df.level.eq("ERROR")
    timeline, groups = summarize(df)
    groups = groups.sort_values(["events", "service", "signature"], ascending=[False, True, True])
    return df, timeline, groups, masked_count


def messages(groups):
    return groups["sample"].drop_duplicates().head(20).str.slice(0, 300).tolist()


def parse_reply(raw):
    result = json.loads(raw)
    fields = ("summary", "hypothesis", "check")
    if not isinstance(result, dict) or any(not isinstance(result.get(k), str) or not result[k].strip() for k in fields):
        raise ValueError("The model returned an incomplete report. Please retry.")
    return result


def report(groups, result):
    evidence = [f"- {r.service} | {r.start} to {r.end} | {r.events} errors | mean {r.mean_ms:.1f} ms | {r.signature}"
                for r in groups.itertuples()]
    return "\n".join(["# Post-incident report", "## Summary", result["summary"], "## Observed impact",
                      "Impact is measured in ERROR records. User impact is unknown.", *evidence,
                      "## Likely causes (hypotheses)", result["hypothesis"], "## Next investigation", result["check"]])
