# =============================================================================
# 0.5 SUBSCRIPTION PAYWALL (UPI + LICENSE KEY via Streamlit Secrets)
# =============================================================================
def check_subscription():
    if st.session_state.get("auth_ok"):
        with st.sidebar:
            st.success(f"✅ Licensed until: {st.session_state.get('auth_expiry')}")
            if st.button("🔒 Logout", use_container_width=True):
                st.session_state["auth_ok"] = False
                st.session_state.pop("auth_expiry", None)
                st.rerun()
        return True

    st.markdown(
        """
        <div class="lq-welcome" style="max-width:520px; margin:60px auto;">
            <p class="lq-title" style="font-size:2rem; margin-bottom:6px;">LEO QUANTA <span class="bolt">⚡</span></p>
            <p class="lq-subtitle" style="margin-bottom:20px;">PREMIUM SUBSCRIPTION ACCESS</p>
            <p style="color:#CBD5E1; font-size:0.9rem; line-height:1.6;">
                Enter your active license key to unlock the live DhanHQ multi-strike scanner.<br>
                <b>New user?</b> Pay via UPI to get your instant key:<br>
                <span style="color:#38BDF8; font-family:'JetBrains Mono', monospace; font-weight:700;">
                    UPI ID: yourname@upi &nbsp;|&nbsp; ₹499 / Month
                </span>
            </p>
            <p style="color:#94A3B8; font-size:0.8rem;">
                After payment, send your screenshot on WhatsApp / Telegram to receive your key.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns([1.2, 2, 1.2])
    with c2:
        entered_key = st.text_input("Enter License Key", type="password", placeholder="e.g. LQ-USER-01")
        if st.button("🔓 Unlock Terminal", type="primary", use_container_width=True):
            licenses = st.secrets.get("licenses", {})
            key = entered_key.strip()
            if key in licenses:
                expiry_str = str(licenses[key]).strip()
                try:
                    expiry_date = datetime.strptime(expiry_str, "%Y-%m-%d").date()
                    today_ist = (datetime.utcnow() + timedelta(hours=5, minutes=30)).date()
                    if today_ist <= expiry_date:
                        st.session_state["auth_ok"] = True
                        st.session_state["auth_expiry"] = expiry_str
                        st.rerun()
                    else:
                        st.error(f"Your license expired on {expiry_str}. Please renew via UPI to continue.")
                except ValueError:
                    st.error("License date format error in secrets. Use YYYY-MM-DD.")
            else:
                st.error("Invalid license key. Please check your key or subscribe via UPI.")
    return False

if not check_subscription():
    st.stop()
