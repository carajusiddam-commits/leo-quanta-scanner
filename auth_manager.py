import hashlib
import json
from pathlib import Path
import streamlit as st

_USERS_FILE = Path(".leo_quanta_users.json")


def _hash_password(password: str, salt: str = "leo_quanta_v2") -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def _load_users() -> dict:
    if _USERS_FILE.exists():
        try:
            data = json.loads(_USERS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def _save_users(users: dict) -> None:
    try:
        _USERS_FILE.write_text(json.dumps(users, indent=2), encoding="utf-8")
    except Exception:
        pass


def _inject_welcome_css() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F8FAFC !important;
            color: #0F172A !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }
        section[data-testid="stSidebar"] {
            display: none !important;
        }
        .block-container {
            max-width: 1220px !important;
            padding-top: 2.2rem !important;
            padding-bottom: 1.5rem !important;
        }

        /* Left Deep Navy Hero Card */
        .lq-hero-card {
            background: linear-gradient(160deg, #071E4D 0%, #051638 65%, #09245C 100%);
            border-radius: 22px;
            padding: 36px 34px;
            color: #FFFFFF;
            box-shadow: 0 20px 45px rgba(7, 27, 73, 0.16);
            min-height: 490px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .lq-suite-pill {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 999px;
            padding: 7px 14px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #E2E8F0;
            margin-bottom: 24px;
        }
        .lq-suite-bolt {
            color: #F59E0B;
        }
        .lq-hero-h1 {
            font-size: 38px;
            font-weight: 900;
            line-height: 1.12;
            letter-spacing: -0.02em;
            color: #FFFFFF;
            margin: 0;
        }
        .lq-hero-h1-gold {
            font-size: 38px;
            font-weight: 900;
            line-height: 1.12;
            letter-spacing: -0.02em;
            color: #F4B942;
            margin: 4px 0 16px 0;
        }
        .lq-hero-desc {
            font-size: 15px;
            color: #CBD5E1;
            margin-bottom: 24px;
            line-height: 1.5;
        }
        .lq-signal-row {
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 26px;
        }
        .lq-sig-pill {
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 999px;
            padding: 8px 14px;
            font-size: 12px;
            color: #E2E8F0;
        }
        .lq-bull { color: #34D399; font-weight: 700; }
        .lq-bear { color: #FB7185; font-weight: 700; }

        .lq-prin-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
        }
        .lq-prin-card {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.11);
            border-radius: 14px;
            padding: 14px 14px;
        }
        .lq-prin-num {
            font-size: 10px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #F4B942;
            text-transform: uppercase;
            margin-bottom: 5px;
        }
        .lq-prin-txt {
            font-size: 13.5px;
            font-weight: 700;
            color: #FFFFFF;
        }

        /* Right Auth Top Header */
        .lq-auth-top {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 18px;
            padding: 24px 26px 20px 26px;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.04);
            margin-bottom: 14px;
        }
        .lq-auth-top-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
        }
        .lq-auth-brand {
            font-size: 12px;
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #1E293B;
        }
        .lq-secure-badge {
            background: #EFF6FF;
            color: #2563EB;
            border: 1px solid #DBEAFE;
            border-radius: 999px;
            padding: 4px 11px;
            font-size: 10.5px;
            font-weight: 700;
            letter-spacing: 0.05em;
        }
        .lq-welcome-h {
            font-size: 28px;
            font-weight: 800;
            color: #0F172A;
            margin: 0 0 4px 0;
        }
        .lq-welcome-sub {
            font-size: 13.5px;
            color: #64748B;
            margin: 0;
        }

        /* Submit button styling */
        div[data-testid="stFormSubmitButton"] > button {
            background: linear-gradient(90deg, #071E4D 0%, #0F3B8C 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 10px !important;
            height: 46px !important;
            font-weight: 700 !important;
            letter-spacing: 0.06em !important;
            margin-top: 8px;
        }
        div[data-testid="stFormSubmitButton"] > button:hover {
            background: linear-gradient(90deg, #0A2A6B 0%, #175CFF 100%) !important;
        }

        /* Footer */
        .lq-login-footer {
            text-align: center;
            margin-top: 28px;
            padding-top: 14px;
            border-top: 1px solid #E2E8F0;
            color: #64748B;
            font-size: 11.5px;
        }
        .lq-login-footer-top {
            font-weight: 800;
            letter-spacing: 0.08em;
            color: #1E293B;
            margin-bottom: 4px;
        }

        @media (max-width: 768px) {
            .lq-prin-grid { grid-template-columns: 1fr; }
            .lq-hero-h1, .lq-hero-h1-gold { font-size: 28px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_welcome_login_page() -> str | None:
    _inject_welcome_css()

    if st.session_state.get("auth_user"):
        return str(st.session_state["auth_user"])

    users = _load_users()
    if not users:
        # Seed a default local user record if no local users file exists yet
        users["siddamraju1"] = {
            "password_hash": _hash_password("leoquanta"),
            "keep_session": True,
        }
        _save_users(users)

    left_col, right_col = st.columns([1.05, 1.0], gap="large")

    with left_col:
        st.markdown(
            """
            <div class="lq-hero-card">
                <div>
                    <div class="lq-suite-pill">
                        <span class="lq-suite-bolt">⚡</span>
                        <span>LEO QUANTA • INSTITUTIONAL ALGO SUITE</span>
                    </div>
                    <div class="lq-hero-h1">TRADE SMARTER.</div>
                    <div class="lq-hero-h1-gold">TRADE WITH DISCIPLINE.</div>
                    <div class="lq-hero-desc">
                        Intelligent Trading. Automated Execution. Capital Protection.
                    </div>
                    <div class="lq-signal-row">
                        <div class="lq-sig-pill"><span class="lq-bull">▲ BULL BREAKOUT</span> • Precision Momentum</div>
                        <div class="lq-sig-pill"><span class="lq-bear">▼ BEAR REJECTION</span> • Risk-Controlled Exits</div>
                    </div>
                </div>
                <div class="lq-prin-grid">
                    <div class="lq-prin-card">
                        <div class="lq-prin-num">PRINCIPLE 01</div>
                        <div class="lq-prin-txt">Trade Less.</div>
                    </div>
                    <div class="lq-prin-card">
                        <div class="lq-prin-num">PRINCIPLE 02</div>
                        <div class="lq-prin-txt">Wait More.</div>
                    </div>
                    <div class="lq-prin-card">
                        <div class="lq-prin-num">PRINCIPLE 03</div>
                        <div class="lq-prin-txt">Protect Capital.</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown(
            """
            <div class="lq-auth-top">
                <div class="lq-auth-top-row">
                    <span class="lq-auth-brand">LEO QUANTA</span>
                    <span class="lq-secure-badge">🔒 SECURE ACCESS</span>
                </div>
                <h2 class="lq-welcome-h">Welcome Back!</h2>
                <p class="lq-welcome-sub">Access your intelligent trading dashboard.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_login, tab_register = st.tabs(["🔑 Login", "📝 Register New User"])

        with tab_login:
            with st.form("lq_welcome_login_form", clear_on_submit=False):
                user_id = st.text_input("User ID", placeholder="Enter your User ID")
                password = st.text_input("Password", type="password", placeholder="Enter your Password")
                keep_session = st.checkbox("Keep session active on this device", value=True)
                submitted = st.form_submit_button("LOGIN", use_container_width=True)

            if submitted:
                uid = (user_id or "").strip()
                if not uid or not password:
                    st.error("Please enter both User ID and Password.")
                else:
                    rec = users.get(uid) or users.get(uid.lower())
                    expected_hash = _hash_password(password)
                    if rec and rec.get("password_hash") == expected_hash:
                        st.session_state["auth_user"] = uid
                        st.session_state["keep_session"] = bool(keep_session)
                        st.rerun()
                    elif not rec:
                        # Allow initial local onboarding if registering via login on a fresh setup
                        st.error("User ID not found. Switch to 'Register New User' to create an account.")
                    else:
                        st.error("Invalid password.")

        with tab_register:
            with st.form("lq_welcome_register_form", clear_on_submit=False):
                new_uid = st.text_input("New User ID", placeholder="Choose a User ID")
                new_pwd = st.text_input("Create Password", type="password", placeholder="Create a Password")
                confirm_pwd = st.text_input("Confirm Password", type="password", placeholder="Re-enter Password")
                reg_submit = st.form_submit_button("REGISTER & CONTINUE", use_container_width=True)

            if reg_submit:
                ruid = (new_uid or "").strip()
                if not ruid or not new_pwd:
                    st.error("User ID and Password are required.")
                elif new_pwd != confirm_pwd:
                    st.error("Passwords do not match.")
                else:
                    users[ruid] = {
                        "password_hash": _hash_password(new_pwd),
                        "keep_session": True,
                    }
                    _save_users(users)
                    st.session_state["auth_user"] = ruid
                    st.session_state["keep_session"] = True
                    st.success("Account registered. Launching dashboard...")
                    st.rerun()

    st.markdown(
        """
        <div class="lq-login-footer">
            <div class="lq-login-footer-top">TRADE LESS • WAIT MORE • PROTECT CAPITAL</div>
            <div>LEO QUANTA | Intelligent Trading Ecosystem • © 2026 LEO QUANTA. All rights reserved.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return None


def require_login_and_token() -> tuple[str, str, str]:
    user = render_welcome_login_page()
    if not user:
        st.stop()

    dhan_client_id = str(st.session_state.get("dhan_client_id", ""))
    dhan_access_token = str(st.session_state.get("dhan_access_token", ""))
    return user, dhan_client_id, dhan_access_token
