import streamlit as st
from services.ingestion import commit_clean_batch, read_uploaded_spreadsheet, validate_and_partition
from services.supabase_client import fetch_ingestion_logs, require_role
from ui.theme import render_hero


def render():
    auth = require_role(["faculty", "admin"])
    render_hero(
        "DUAL-PATH INGESTION • PANDERA + HMAC SHEETS SYNC",
        "Upload Spreadsheets & Monitor Live Google Sheets Sync",
        "Upload CSV/Excel files with automated Pandera schema validation and invalid-row quarantine, or inspect real-time Google Sheets sync logs.",
    )

    tab_upload, tab_logs, tab_guide = st.tabs(["Upload CSV / Excel", "Sync & Upload Audit Logs", "Google Sheets Setup"])

    with tab_upload:
        col1, col2 = st.columns([1, 2])
        dataset_type = col1.radio("Dataset Type", ["attendance", "marks"], format_func=lambda x: x.title())
        uploaded = col2.file_uploader("Upload `.csv` or `.xlsx` file", type=["csv", "xlsx"])

        if uploaded:
            df, raw_bytes, source_kind = read_uploaded_spreadsheet(uploaded)
            clean_df, quarantined_df = validate_and_partition(df, dataset_type)

            m1, m2, m3 = st.columns(3)
            m1.metric("Rows Parsed", len(df))
            m2.metric("Valid Rows Ready", len(clean_df))
            m3.metric("Quarantined Rows", len(quarantined_df))

            if not quarantined_df.empty:
                st.warning(
                    f"{len(quarantined_df)} invalid rows were quarantined and will NOT block valid records."
                )
                st.dataframe(quarantined_df, width="stretch", hide_index=True)
                st.download_button(
                    "Download Rejected Rows CSV",
                    data=quarantined_df.to_csv(index=False).encode("utf-8"),
                    file_name=f"quarantined_{dataset_type}.csv",
                    mime="text/csv",
                )

            if not clean_df.empty:
                st.markdown("#### Clean Preview (First 15 Rows)")
                st.dataframe(clean_df.head(15), width="stretch", hide_index=True)

                if st.button(f"Commit {len(clean_df)} Valid Rows to Supabase", type="primary"):
                    with st.spinner("Executing timestamp-guarded batch UPSERT..."):
                        result = commit_clean_batch(
                            clean_df=clean_df,
                            quarantined_df=quarantined_df,
                            dataset_type=dataset_type,
                            source_kind=source_kind,
                            raw_bytes=raw_bytes,
                            filename=uploaded.name,
                            user_id=auth["user_id"],
                        )
                    st.cache_data.clear()
                    st.success(
                        f"Batch committed! Upserted: {result['rows_upserted']} | Rejected: {result['rows_rejected']}"
                    )
                    if result["storage_path"]:
                        st.caption(f"Raw file archived at `{result['storage_path']}`")

    with tab_logs:
        logs = fetch_ingestion_logs()
        if logs.empty:
            st.info("No upload or Google Sheets sync events logged yet.")
        else:
            st.dataframe(
                logs[["created_at", "source", "rows_received", "rows_upserted", "rows_rejected", "file_storage_path"]],
                width="stretch",
                hide_index=True,
            )

    with tab_guide:
        st.markdown(
            """
            #### Connect Your Live Google Sheet in 4 Steps
            1. Create a Google Sheet with two tabs named **`Attendance`** and **`Marks`** (import the templates generated in `sample_data/`).
            2. Open **Extensions → Apps Script**, paste `apps_script/sync.gs`, and save.
            3. Go to **Project Settings → Script Properties** and add:
               - `EDGE_FUNCTION_URL` = `https://<PROJECT_REF>.supabase.co/functions/v1/sheets-sync`
               - `SHEETS_WEBHOOK_SECRET` = `<same secret configured via supabase secrets set>`
            4. In **Triggers**, add two **Installable Triggers**:
               - `handleSheetEdit` → *From spreadsheet* → *On edit*
               - `reconcileAllTabs` → *Time-driven* → *Every 15 minutes*
            """
        )


render()