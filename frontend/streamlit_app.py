import os
import time

import requests
import streamlit as st


API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1").rstrip("/")
API_KEY = os.getenv("API_KEY", "")


def api_headers() -> dict[str, str]:
    if not API_KEY:
        return {}
    return {"X-API-Key": API_KEY}


def upload_document(uploaded_file) -> dict:
    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            "application/pdf",
        )
    }
    response = requests.post(
        f"{API_BASE_URL}/documents/upload",
        headers=api_headers(),
        files=files,
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def start_analysis(document_id: str, company_name: str, fiscal_year: str) -> dict:
    response = requests.post(
        f"{API_BASE_URL}/research/analyze",
        headers=api_headers(),
        json={
            "document_id": document_id,
            "company_name": company_name,
            "fiscal_year": fiscal_year,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def get_status(document_id: str) -> dict:
    response = requests.get(
        f"{API_BASE_URL}/research/status/{document_id}",
        headers=api_headers(),
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def get_report(document_id: str) -> requests.Response:
    return requests.get(
        f"{API_BASE_URL}/reports/{document_id}",
        headers=api_headers(),
        timeout=30,
    )


st.set_page_config(
    page_title="Financial Research Agent",
    layout="wide",
)

st.title("Financial Research Agent")
st.caption(
    "Upload an annual report PDF, run the LangGraph workflow, "
    "and review the generated financial research report."
)

with st.sidebar:
    st.subheader("Connection")
    st.write(API_BASE_URL)
    st.caption(
        "Set API_BASE_URL and API_KEY to point this dashboard at another backend."
    )

uploaded_file = st.file_uploader("Annual report PDF", type=["pdf"])
company_name = st.text_input("Company name", value="Acme Financial Services")
fiscal_year = st.text_input("Fiscal year", value="2024")

left, right = st.columns([1, 2])

with left:
    if st.button(
        "Upload PDF",
        disabled=uploaded_file is None,
        use_container_width=True,
    ):
        try:
            result = upload_document(uploaded_file)
            st.session_state["document_id"] = result["id"]
            st.success("PDF uploaded and processing started.")
        except requests.HTTPError as exc:
            st.error(f"Upload failed: {exc.response.text}")
        except requests.RequestException as exc:
            st.error(f"Could not reach API: {exc}")

    document_id = st.text_input(
        "Document ID",
        value=st.session_state.get("document_id", ""),
        placeholder="Paste an existing document UUID",
    )
    st.session_state["document_id"] = document_id

    if st.button("Run Analysis", disabled=not document_id, use_container_width=True):
        try:
            result = start_analysis(document_id, company_name, fiscal_year)
            st.success(result["message"])
        except requests.HTTPError as exc:
            st.error(f"Analysis failed: {exc.response.text}")
        except requests.RequestException as exc:
            st.error(f"Could not reach API: {exc}")

    if st.button("Refresh Status", disabled=not document_id, use_container_width=True):
        try:
            status = get_status(document_id)
            st.session_state["status"] = status["status"]
        except requests.HTTPError as exc:
            st.error(f"Status check failed: {exc.response.text}")
        except requests.RequestException as exc:
            st.error(f"Could not reach API: {exc}")

    st.metric("Status", st.session_state.get("status", "not started"))

with right:
    st.subheader("Report")
    active_doc_id = st.session_state.get("document_id", "")
    if st.button("Load Report", disabled=not active_doc_id):
        with st.spinner("Fetching report..."):
            try:
                response = get_report(active_doc_id)
                if response.status_code == 202:
                    st.info(
                        response.json().get("detail", "Report is still processing.")
                    )
                else:
                    response.raise_for_status()
                    st.session_state["report_markdown"] = response.json()[
                        "report_markdown"
                    ]
            except requests.HTTPError as exc:
                st.error(f"Report fetch failed: {exc.response.text}")
            except requests.RequestException as exc:
                st.error(f"Could not reach API: {exc}")

    report = st.session_state.get("report_markdown")
    if report:
        st.markdown(report)
    elif active_doc_id:
        st.info("Run analysis, then load the report when processing is complete.")
    else:
        st.info("Upload a PDF or paste a document ID to begin.")

if st.session_state.get("status") == "analyzing":
    time.sleep(2)
    st.rerun()
