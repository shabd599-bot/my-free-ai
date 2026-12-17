- Offline extractive search over manually supplied transcriptions.
        - Draft evidence manifest and cyber-fraud incident brief.

        **Not implemented in this single-file prototype**
        - OCR, image preprocessing or payment-field extraction.
        - Audio ENF analysis, deepfake detection or voice authentication.
        - Automatic WhatsApp/email parsing from proprietary formats.
        - Full 12-tab / 30-module architecture from the SAKSHYA Code Book.
        - Role-based access control, encryption-at-rest key management,
          external timestamping, immutable/WORM storage or production backup.
        - Certified BSA forms, bank/PSP integrations or automatic freeze requests.
        - Calibrated ML model, validated multilingual NLP or operational accuracy claims.
        """
    )

    st.subheader("Audit ledger")
    with db_connection() as conn:
        log_rows = conn.execute(
            """
            SELECT sequence, timestamp_ist, actor, action, object_id,
                   details_json, previous_hash, record_hash
            FROM audit_log ORDER BY sequence DESC LIMIT 500
            """
        ).fetchall()
    if log_rows:
        st.dataframe(pd.DataFrame([dict(r) for r in log_rows]), use_container_width=True, hide_index=True)
    else:
        st.info("No audit events yet.")

st.divider()
st.caption(
    "SAKSHYA is an investigative triage prototype. Automated indicators are leads, "
    "not verdicts. Verify originals, document limitations, and obtain authorised "
    "legal and forensic review before operational use."
)
