import hashlib
import io
import json
import os
from datetime import timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import APIError, Groq

from analysis_core import analyze, messages, parse_reply, report, select_records, summarize

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Server Log Incident Summarizer", layout="wide")
st.title("Server Log Incident Summarizer")
st.caption("Use synthetic or public, non-confidential logs. All times are UTC.")
upload = st.file_uploader("Upload server logs", type="csv")
data = upload.getvalue() if upload is not None else (ROOT / "data/server_logs.csv").read_bytes()
if upload is None:
    st.info("Showing the included synthetic sample.")
try:
    df, timeline, groups, masked = analyze(io.BytesIO(data))
except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
    st.error(f"Cannot read this CSV. {exc}")
    st.stop()

st.subheader("Filters and search")
filter_columns = st.columns([1, 1])
services = sorted(df.service.unique().tolist())
with filter_columns[0]:
    selected_services = st.multiselect("Service sections", services, default=services)
with filter_columns[1]:
    search_query = st.text_input("Search logs", placeholder="Search any CSV field")

sort_columns = st.columns([2, 1])
sort_fields = {
    "Event count": "events",
    "Start time": "start",
    "End time": "end",
    "Product / service": "service",
    "Mean response time": "mean_ms",
    "Incident message": "signature",
}
with sort_columns[0]:
    sort_label = st.selectbox("Sort incidents by", list(sort_fields))
with sort_columns[1]:
    sort_order = st.selectbox("Sort order", ["Descending", "Ascending"])

if not selected_services:
    st.warning("Select at least one service section.")
    st.stop()

query = search_query.strip()
data_hash = hashlib.sha256(data).hexdigest()
source_id = data_hash[:12]
selected_ranges = {}
filtered_sections = []
grouped_sections = []
timeline_sections = []
section_tabs = st.tabs(selected_services)

for service, section_tab in zip(selected_services, section_tabs):
    with section_tab:
        service_df = df[df.service.eq(service)]
        timestamps = service_df.timestamp.dt.tz_convert("UTC").dt.tz_localize(None)
        minimum_time = timestamps.min().floor("min").to_pydatetime()
        maximum_time = timestamps.max().ceil("min").to_pydatetime()
        service_id = hashlib.sha256(service.encode()).hexdigest()[:8]
        widget_id = f"{source_id}-{service_id}"
        time_modes = ["Range slider", "Manual entry"] if minimum_time < maximum_time else ["Manual entry"]
        time_mode = st.segmented_control(
            "Time range input",
            time_modes,
            default=time_modes[0],
            key=f"time-mode-{widget_id}",
        )
        if time_mode == "Range slider":
            selected_start, selected_end = st.slider(
                "Time range (UTC)",
                min_value=minimum_time,
                max_value=maximum_time,
                value=(minimum_time, maximum_time),
                step=min(timedelta(minutes=1), maximum_time - minimum_time),
                format="YYYY-MM-DD HH:mm:ss",
                key=f"time-range-{widget_id}",
            )
        else:
            start_column, end_column = st.columns(2)
            with start_column:
                selected_start = st.datetime_input(
                    "Start time (UTC)",
                    value=minimum_time,
                    min_value=minimum_time,
                    max_value=maximum_time,
                    format="YYYY-MM-DD",
                    key=f"time-start-{widget_id}",
                )
            with end_column:
                selected_end = st.datetime_input(
                    "End time (UTC)",
                    value=maximum_time,
                    min_value=minimum_time,
                    max_value=maximum_time,
                    format="YYYY-MM-DD",
                    key=f"time-end-{widget_id}",
                )

        response_minimum = float(service_df.response_ms.min())
        response_maximum = float(service_df.response_ms.max())
        status_minimum = int(service_df.status_code.min())
        status_maximum = int(service_df.status_code.max())
        response_step = (
            1.0 if pd.api.types.is_integer_dtype(service_df.response_ms) else 0.01
        )
        numeric_modes = ["Range slider", "Manual entry"]
        numeric_mode = st.segmented_control(
            "Numeric filter input",
            numeric_modes,
            default=numeric_modes[0],
            key=f"numeric-mode-{widget_id}",
        )

        if response_minimum == response_maximum:
            st.caption(f"Response time (ms) is fixed at {response_minimum:g}.")
            response_ms_range = (response_minimum, response_maximum)
        elif numeric_mode == "Range slider":
            response_ms_range = st.slider(
                "Response time (ms)",
                min_value=response_minimum,
                max_value=response_maximum,
                value=(response_minimum, response_maximum),
                step=response_step,
                key=f"response-range-{widget_id}",
            )
        else:
            response_columns = st.columns(2)
            with response_columns[0]:
                response_min_selected = st.number_input(
                    "Minimum response time (ms)",
                    min_value=response_minimum,
                    max_value=response_maximum,
                    value=response_minimum,
                    step=response_step,
                    key=f"response-min-{widget_id}",
                )
            with response_columns[1]:
                response_max_selected = st.number_input(
                    "Maximum response time (ms)",
                    min_value=response_minimum,
                    max_value=response_maximum,
                    value=response_maximum,
                    step=response_step,
                    key=f"response-max-{widget_id}",
                )
            response_ms_range = (response_min_selected, response_max_selected)

        if status_minimum == status_maximum:
            st.caption(f"Status code is fixed at {status_minimum}.")
            status_code_range = (status_minimum, status_maximum)
        elif numeric_mode == "Range slider":
            status_code_range = st.slider(
                "Status code",
                min_value=status_minimum,
                max_value=status_maximum,
                value=(status_minimum, status_maximum),
                step=1,
                key=f"status-range-{widget_id}",
            )
        else:
            status_columns = st.columns(2)
            with status_columns[0]:
                status_min_selected = st.number_input(
                    "Minimum status code",
                    min_value=status_minimum,
                    max_value=status_maximum,
                    value=status_minimum,
                    step=1,
                    format="%d",
                    key=f"status-min-{widget_id}",
                )
            with status_columns[1]:
                status_max_selected = st.number_input(
                    "Maximum status code",
                    min_value=status_minimum,
                    max_value=status_maximum,
                    value=status_maximum,
                    step=1,
                    format="%d",
                    key=f"status-max-{widget_id}",
                )
            status_code_range = (status_min_selected, status_max_selected)

        selected_ranges[service] = {
            "time": (selected_start.isoformat(), selected_end.isoformat()),
            "response_ms": tuple(float(value) for value in response_ms_range),
            "status_code": tuple(int(value) for value in status_code_range),
        }
        if selected_start > selected_end:
            st.warning("Start time must be earlier than or equal to end time.")
            continue

        if response_ms_range[0] > response_ms_range[1]:
            st.warning("Minimum response time must be less than or equal to its maximum.")
            continue
        if status_code_range[0] > status_code_range[1]:
            st.warning("Minimum status code must be less than or equal to its maximum.")
            continue

        filtered_service = select_records(
            df,
            selected_start,
            selected_end,
            [service],
            query,
            response_ms_range,
            status_code_range,
        )
        if filtered_service.empty:
            st.info("No records match this service's selected filters and search.")
            continue

        first_window = pd.to_datetime(selected_start, utc=True).floor("15min")
        last_window = pd.to_datetime(selected_end, utc=True).floor("15min")
        history = select_records(
            df,
            first_window - pd.Timedelta(minutes=15),
            first_window - pd.Timedelta(nanoseconds=1),
            [service],
            query,
            response_ms_range,
            status_code_range,
        )
        timeline, groups = summarize(filtered_service, history)
        timeline = timeline[timeline.window.between(first_window, last_window)]
        timeline_sections.append(timeline)
        groups = groups.sort_values(
            sort_fields[sort_label],
            ascending=sort_order == "Ascending",
            kind="stable",
        )
        filtered_sections.append(filtered_service)
        grouped_sections.append(groups)

        st.caption(
            f"Showing {len(filtered_service)} of {len(service_df)} records · "
            f"{int(filtered_service.error.sum())} errors"
        )
        with st.expander("Preview sanitized records"):
            st.dataframe(filtered_service.iloc[:50, :6], hide_index=True)

if not filtered_sections:
    st.info("No records match the selected service sections, time ranges, and search.")
    st.stop()

filtered_df = pd.concat(filtered_sections, ignore_index=True)
groups = pd.concat(grouped_sections, ignore_index=True)
groups = groups.sort_values(
    sort_fields[sort_label],
    ascending=sort_order == "Ascending",
    kind="stable",
)
st.caption(
    f"Showing {len(filtered_df)} of {int(df.service.isin(selected_services).sum())} "
    f"records across selected sections · {int(filtered_df.error.sum())} errors · "
    f"{masked} sensitive values masked in uploaded file"
)
st.subheader("Error timeline")
timeline_services = st.multiselect(
    "Services to display",
    selected_services,
    default=selected_services,
    key=f"timeline-services-{source_id}",
)
if timeline_services:
    timeline = pd.concat(timeline_sections, ignore_index=True)
    timeline = timeline[timeline.service.isin(timeline_services)]
    chart = alt.Chart(timeline).encode(
        x="window:T",
        y="errors:Q",
        color="service:N",
        tooltip=["service", "window:T", "errors", "previous", "spike"],
    )
    st.altair_chart(
        chart.mark_line(point=True)
        + chart.transform_filter(alt.datum.spike).mark_point(
            shape="diamond", size=160, filled=True, stroke="black"
        ),
        use_container_width=True,
        key=f"timeline-{source_id}",
    )
    st.caption(
        "Diamonds mark windows with at least five errors and at least double "
        "the previous quarter-hour count. Silent windows count as zero."
    )
else:
    st.info("Select one or more services to display the timeline.")

st.subheader("Grouped incidents")
incident_services = st.multiselect(
    "Services in incident table",
    selected_services,
    default=selected_services,
    key=f"incident-services-{source_id}",
)
selected_groups = groups[groups.service.isin(incident_services)]
st.caption(f"Showing {len(selected_groups)} of {len(groups)} grouped incidents.")
if selected_groups.empty:
    st.info("No grouped incidents match the selected services and filters.")
else:
    st.dataframe(selected_groups, hide_index=True, use_container_width=True)

if groups.empty:
    st.success("No ERROR records found in the selected sections and ranges.")
    st.stop()
if selected_groups.empty:
    st.info("Select at least one service with grouped incidents to generate a report.")
    st.stop()

samples = messages(selected_groups)
with st.expander("Review the exact samples sent to Groq"):
    st.json(samples)
filter_state = {
    "ranges": selected_ranges,
    "services": selected_services,
    "incident_services": incident_services,
    "query": query,
    "sort": sort_fields[sort_label],
    "ascending": sort_order == "Ascending",
}
key = hashlib.sha256(data + json.dumps(filter_state, sort_keys=True).encode()).hexdigest()
if st.button("Generate incident report"):
    try:
        try:
            token = st.secrets.get("GROQ_API_KEY")
        except FileNotFoundError:
            token = None
        token = token or os.getenv("GROQ_API_KEY")
        if not token:
            raise ValueError("Configure GROQ_API_KEY in Streamlit secrets or .env.")
        client = Groq(api_key=token, timeout=30, max_retries=1)
        response = client.chat.completions.create(model=os.getenv("GROQ_MODEL") or "qwen/qwen3.8-27b",
            temperature=0, response_format={"type":"json_object"}, messages=[
                {"role":"system", "content":(ROOT / "prompts/v2.txt").read_text()},
                {"role":"user", "content":json.dumps(samples)}])
        raw = response.choices[0].message.content if response.choices else ""
        st.session_state["report"] = (key, report(selected_groups, parse_reply(raw or "")))
    except APIError:
        st.error("Groq could not complete the request. Check the key, model access, connection and rate limit, then retry.")
    except (ValueError, TypeError) as exc:
        st.error(str(exc))
saved = st.session_state.get("report")
if saved and saved[0] == key:
    st.markdown(saved[1])
    st.download_button("Download Markdown report", saved[1], "incident-report.md", "text/markdown")
