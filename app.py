.session_state["dossier_generated"] = True
mule_upis = sorted({e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")})
suspect_phones = sorted({f"{e.get('value', '')} [{e.get('geo_origin', '')}]" for e in entity_items if "Phone" in e.get("type", "")})
ev_id_list = ", ".join([v.get("evidence_id", "") for v in vault_items])
if st.session_state.get("ncrp_generated", False) and vault_items:
hop_lines = [f"   - [{h.get('layer')}] {h.get('bank')} ({h.get('ifsc')}): {h.get('to_acct')} | INR {h.get('amount_inr'):,} | UTR: {h.get('utr')} [{h.get('status')}]" for h in bank_hops]
freeze_text = "\n".join(["URGENT MULTI-BANK NOTICE UNDER SECTION 94 BNSS / I4C 1930 FREEZE PROTOCOL", f"Date/Time: {now_ist()} | Total Flagged Fraud Value: INR {total_amt:,.2f}", "-" * 65, "To: Nodal Officers (NPCI / Axis / HDFC / ICICI / SBI / YES Bank)", f"1. Primary Mule UPI / Wallets: {', '.join(mule_upis) if mule_upis else 'None'}", f"2. Suspected Numbers & Geo-Origins: {', '.join(suspect_phones) if suspect_phones else 'None'}", "3. Traced Downstream Bank Dispersion Trail:", *(hop_lines if hop_lines else ["   - No downstream hops logged yet."]), f"4. Sealed Evidence IDs: {ev_id_list}", "Action Requested: Immediate debit freeze across all Layer-1/Layer-2 beneficiary accounts and KYC/IP log preservation."])
st.code(freeze_text, language="text")
st.download_button("Download Multi-Bank Sec. 94 Freeze Notice", freeze_text, "MultiBank_Sec94_Freeze_Notice.txt")
if st.session_state.get("audit_generated", False) and vault_items:
audit_text = "\n".join(["SAKSHYA CYBER CELL — SHA-256 DIGITAL ARTIFACT INTEGRITY LOG", f"Generated On: {now_ist()} | Chain Integrity: {verify_chain() [1]}", "-" * 65] + [f"ID: {v.get('evidence_id', '')} | Source: {v.get('source', '')} | Officer/Ref: {v.get('by', '')}\nSHA-256 Digest: {v.get('sha256', '')}\n" for v in vault_items])
st.code(audit_text, language="text")
st.download_button("Download SHA-256 Integrity Log", audit_text, "SAKSHYA_Hash_Integrity_Log.txt")
if st.session_state.get("dossier_generated", False) and vault_items:
vault_rows_html = "".join([f"{v.get('evidence_id')}{v.get('source')}{v.get('by')}{v.get('sha256')}" for v in vault_items])
hop_rows_html = "".join([f"{h.get('layer')}{h.get('bank')} ({h.get('ifsc')}){h.get('to_acct')}INR {h.get('amount_inr'):,}{h.get('utr')}{h.get('status')}" for h in bank_hops])
html_dossier = f"SAKSHYA Cyber Cell Dossierbody{{font-family:Arial,sans-serif;padding:32px;}}h1{{color:#4F46E5;border-bottom:2px solid #4F46E5;padding-bottom:8px;}}table{{width:100%;border-collapse:collapse;margin:12px 0 20px 0;}}th,td{{border:1px solid #CBD5E1;padding:9px;text-align:left;font-size:13px;}}th{{background:#F1F5F9;}}.box{{background:#F8FAFC;border-left:4px solid #4F46E5;padding:14px;margin:16px 0;}}SAKSHYA | Cyber Cell Forensics & Global Geo-Trail DossierGenerated: {now_ist()} | Chain Integrity: {verify_chain() [1]} | Total Fraud Value: INR {total_amt:,.2f}Suspected Mule UPIs / Wallets: {', '.join(mule_upis) if mule_upis else 'None'}
Suspected Numbers & Foreign Origins: {', '.join(suspect_phones) if suspect_phones else 'None'}1. Multi-Layer Bank Fund Dispersion TrailLayerBank (IFSC)Beneficiary AccountAmountUTRStatus{hop_rows_html}2. Cryptographically Sealed Evidence VaultIDSourceOfficer/RefSHA-256 Digest{vault_rows_html}"
st.download_button("⬇️ Download Printable Cyber Cell Dossier (.html)", html_dossier, "SAKSHYA_CyberCell_Dossier.html", mime="text/html")
