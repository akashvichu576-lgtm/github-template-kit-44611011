import streamlit as st
import json
from groq import Groq

st.title("Hallucination Log - Invoice Extractor")

api_key = st.sidebar.text_input("Enter Groq API Key", type="password")

c = Groq(api_key=api_key) if api_key else None

t = st.text_area("Paste a messy invoice/email")

p = """
Return ONLY valid JSON.
No markdown, no code fences, no explanation.

Return keys:
name (person being billed),
date (invoice date),
amount,
category.

From:
""" + t

if st.button("Extract", key="extract_invoice"):
    if not t:
        st.warning("Please enter invoice or email text.")
    elif not c:
        st.warning("Please enter your Groq API key.")
    else:

        j = None
        r = ""

        for n in range(1, 4):
            try:
                response = c.chat.completions.create(
                    model="openai/gpt-oss-120b",
                    messages=[
                        {"role": "user", "content": p}
                    ]
                )

                r = response.choices[0].message.content
                j = json.loads(r)
                break

            except (ValueError, TypeError):
                j = None

            except Exception as e:
                st.error(f"API Error: {e}")
                break

        if j:
            st.json(j)
        else:
            st.error(f"Failed after {n} tries: {r}")

        with open("day3.md", "a") as f:
            f.write(
                f"| {t[:40]} | valid={bool(j)} | tries={n} | "
                f"FIELDS CORRECT: ?/4 |\n"
            )