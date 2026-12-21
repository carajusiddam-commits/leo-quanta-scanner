import hashlib
import json
import os
import time
import streamlit as st

CREDENTIALS_FILE = "leo_quanta_credentials.json"
USERS_FILE = "leo_quanta_users.json"

DEFAULT_PROXY_HOST = "ipv6-mumbai.trueip.in"
DEFAULT_PROXY_PORT = "11520"
DEFAULT_PROXY_USER = "u1520_2bb8dc27"
DEFAULT_PROXY_PASS = "J9KGQL8RP2AX5Rks"

DEFAULT_USERS = {
    "admin": "LeoQuanta@2026",
    "siddam": "Raju@2026",
}


def _default_proxy_url() -> str:
    return f"http://{DEFAULT_PROXY_USER}:{DEFAULT_PROXY_PASS}@{DEFAULT_PROXY_HOST}:{DEFAULT_PROXY_PORT}"


def apply_proxy_env(proxy_url: str) -> None:
    p = (proxy_url or "").strip()
    if p:
        os.environ["HTTP_PROXY"] = p
        os.environ["HTTPS_PROXY"] = p
        os.environ["http_proxy"] = p
        os.environ["https_proxy"] = p


def _hash_pass(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_registered_users() -> dict:
    hashed_users = {uid.strip(): _hash_pass(pwd) for uid, pwd in DEFAULT_USERS.items()}

    try:
        secret_users = st.secrets.get("users", {})
        if isinstance(secret_users, dict):
            for uid, pwd in secret_users.items():
                clean_uid = str(uid).strip()
                if clean_uid and str(pwd):
                    hashed_users[clean_uid] = _hash_pass(str(pwd))
    except Exception:
        pass

    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                disk_users = json.load(f)
                if isinstance(disk_users, dict):
                    for uid, h in disk_users.items():
                        clean_uid = str(uid).strip()
                        if clean_uid and str(h).strip():
                            hashed_users[clean_uid] = str(h).strip()
        except Exception:
            pass

    session_users = st.session_state.get("lq_registered_users", {})
    if isinstance(session_users, dict):
        for uid, h in session_users.items():
            clean_uid = str(uid).strip()
            if clean_uid and str(h).strip():
                hashed_users[clean_uid] = str(h).strip()

    return hashed_users


def register_new_user(user_id: str, password: str, confirm_password: str) -> tuple[bool, str]:
    clean_uid = (user_id or "").strip()
    pwd = password or ""
    cpwd = confirm_password or ""

    if len(clean_uid) < 3:
        return False, "User ID must be at least 3 characters."
    if len(pwd) < 6:
        return False, "Password must be at least 6 characters."
    if pwd != cpwd:
        return False, "Password and Confirm Password do not match."

    users = load_registered_users()
    if clean_uid in users:
        return False, f"User ID '{clean_uid}' already exists. Please sign in or choose another User ID."

    pwd_hash = _hash_pass(pwd)

    session_users = dict(st.session_state.get("lq_registered_users", {}))
    session_users[clean_uid] = pwd_hash
    st.session_state["lq_registered_users"] = session_users

    disk_users = {}
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    disk_users = loaded
        except Exception:
            disk_users = {}

    disk_users[clean_uid] = pwd_hash
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(disk_users, f, indent=2)
    except Exception:
        pass

    return True, f"Account created for '{clean_uid}'. You can now sign in."


def verify_user_login(user_id: str, password: str) -> bool:
    uid = (user_id or "").strip()
    pwd = password or ""
    if not uid or not pwd:
        return False
    users = load_registered_users()
    if uid not in users:
        return False
    return users[uid] == _hash_pass(pwd)


def _user_vault(active_user: str) -> dict:
    vaults = st.session_state.get("lq_user_dhan_vault", {})
    if not isinstance(vaults, dict):
        vaults = {}
    user_rec = vaults.get(active_user, {})
    return dict(user_rec) if isinstance(user_rec, dict) else {}


def get_user_dhan_session(active_user: str) -> dict:
    rec = _user_vault(active_user)
    default_proxy = str(
        rec.get("proxy_url")
        or st.secrets.get("DHAN_PROXY_URL", "")
        or _default_proxy_url()
    ).strip()

    client_id = str(rec.get("dhan_client_id", "") or "").strip()
    access_token = str(rec.get("dhan_access_token", "") or "").strip()
    connected_at = float(rec.get("connected_at", 0.0) or 0.0)
    verified = bool(rec.get("verified", False))

    # 24-hour token expiry guard (86400 seconds)
    token_expired = False
    if connected_at > 0 and (time.time() - connected_at) >= 86400:
        token_expired = True
        verified = False

    return {
        "dhan_client_id": client_id,
        "dhan_access_token": access_token,
        "proxy_url": default_proxy,
        "verified": verified and bool(client_id and access_token) and not token_expired,
        "token_expired": token_expired,
        "connected_at": connected_at,
    }


def save_user_dhan_connection(
    active_user: str,
    dhan_client_id: str,
    dhan_access_token: str,
    proxy_url: str,
    verified: bool = True,
) -> None:
    clean_id = (dhan_client_id or "").strip()
    clean_tok = (dhan_access_token or "").strip()
    clean_pxy = (proxy_url or "").strip() or _default_proxy_url()

    vaults = dict(st.session_state.get("lq_user_dhan_vault", {}))
    vaults[active_user] = {
        "dhan_client_id": clean_id,
        "dhan_access_token": clean_tok,
        "proxy_url": clean_pxy,
        "verified": bool(verified and clean_id and clean_tok),
        "connected_at": time.time() if verified else 0.0,
    }
    st.session_state["lq_user_dhan_vault"] = vaults

    st.session_state["lq_dhan_client_id"] = clean_id
    st.session_state["lq_dhan_access_token"] = clean_tok
    st.session_state["lq_dhan_proxy_url"] = clean_pxy
    st.session_state["dhan_client_id"] = clean_id
    st.session_state["dhan_access_token"] = clean_tok
    st.session_state["token_verified"] = bool(verified and clean_id and clean_tok)
    apply_proxy_env(clean_pxy)


def mark_user_token_expired(active_user: str) -> None:
    vaults = dict(st.session_state.get("lq_user_dhan_vault", {}))
    rec = dict(vaults.get(active_user, {}))
    rec["verified"] = False
    rec["token_expired"] = True
    vaults[active_user] = rec
    st.session_state["lq_user_dhan_vault"] = vaults
    st.session_state["token_verified"] = False
    st.session_state["lq_force_dhan_page"] = True


def clear_all_session_and_disk_credentials() -> None:
    keys_to_clear = [
        "lq_authenticated",
        "lq_active_user",
        "lq_dhan_client_id",
        "lq_dhan_access_token",
        "lq_dhan_proxy_url",
        "lq_force_dhan_page",
        "lq_dhan_just_connected",
        "auth_user",
        "dhan_client_id",
        "dhan_access_token",
        "token_verified",
        "lq_cred_user_id",
        "lq_cred_dhan_client_id",
        "lq_cred_dhan_access_token",
        "lq_cred_proxy_url",
        "paper_orders",
        "real_orders",
        "v2_paper_on",
        "v2_real_on",
    ]
    for k in keys_to_clear:
        st.session_state.pop(k, None)

    if os.path.exists(CREDENTIALS_FILE):
        try:
            os.remove(CREDENTIALS_FILE)
        except Exception:
            pass


def _complete_login(clean_uid: str) -> None:
    preserved_users = st.session_state.get("lq_registered_users", {})
    preserved_vault = st.session_state.get("lq_user_dhan_vault", {})
    preserved_theme = st.session_state.get("v2_theme", "Day Mode")

    for k in list(st.session_state.keys()):
        st.session_state.pop(k, None)

    st.session_state["v2_theme"] = preserved_theme
    st.session_state["lq_registered_users"] = preserved_users
    st.session_state["lq_user_dhan_vault"] = preserved_vault
    st.session_state["lq_authenticated"] = True
    st.session_state["lq_active_user"] = clean_uid
    st.session_state["auth_user"] = clean_uid
    st.session_state["lq_force_dhan_page"] = True
    st.rerun()


def _inject_fintech_auth_css() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: linear-gradient(135deg, #f8fafc 0%, #eef2f7 55%, #f8fafc 100%);
            color: #0f172a;
        }
        .lq-brand-panel {
            background: linear-gradient(155deg, #071937 0%, #0d2b5e 55%, #123c82 100%);
            border-radius: 20px;
            padding: 36px 32px;
            color: #ffffff;
            box-shadow: 0 20px 45px rgba(7, 25, 55, 0.18);
            border: 1px solid rgba(212, 175, 55, 0.35);
            position: relative;
            overflow: hidden;
            min-height: 520px;
        }
        .lq-brand-badge {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(212, 175, 55, 0.14);
            border: 1px solid rgba(212, 175, 55, 0.45);
            color: #f3d27a;
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.08em;
            margin-bottom: 18px;
        }
        .lq-brand-title {
            font-size: 34px;
            font-weight: 800;
            letter-spacing: -0.02em;
            line-height: 1.15;
            margin: 0 0 12px 0;
            color: #ffffff;
        }
        .lq-gold-accent {
            color: #e6c15c;
        }
        .lq-brand-sub {
            font-size: 15px;
            color: #cbd5e1;
            line-height: 1.55;
            margin-bottom: 24px;
        }
        .lq-market-strip {
            display: flex;
            gap: 12px;
            flex-wrap: wrap;
            margin-bottom: 24px;
        }
        .lq-market-chip {
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 12px;
            padding: 10px 14px;
            font-size: 12px;
            color: #e2e8f0;
        }
        .lq-bull { color: #34d399; font-weight: 700; }
        .lq-bear { color: #fb7185; font-weight: 700; }
        .lq-pillars-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
            margin-top: 10px;
        }
        .lq-pillar-card {
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid rgba(212, 175, 55, 0.28);
            border-radius: 14px;
            padding: 14px;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }
        .lq-pillar-card:hover {
            transform: translateY(-2px);
            border-color: #e6c15c;
        }
        .lq-pillar-num {
            color: #e6c15c;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 0.08em;
        }
        .lq-pillar-name {
            color: #ffffff;
            font-size: 15px;
            font-weight: 700;
            margin-top: 4px;
        }
        .lq-auth-card {
            background: #ffffff;
            border-radius: 20px;
            padding: 28px 28px 22px 28px;
            border: 1px solid #e2e8f0;
            box-shadow: 0 16px 38px rgba(15, 23, 42, 0.08);
        }
        .lq-auth-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 8px;
        }
        .lq-lock-pill {
            background: #eff6ff;
            color: #1d4ed8;
            border: 1px solid #bfdbfe;
            border-radius: 999px;
            padding: 4px 10px;
            font-size: 11px;
            font-weight: 700;
        }
        .lq-auth-heading {
            font-size: 25px;
            font-weight: 800;
            color: #0a1f44;
            margin: 4px 0;
        }
        .lq-auth-sub {
            font-size: 13.5px;
            color: #64748b;
            margin-bottom: 16px;
        }
        .stButton > button[kind="primary"],
        .stFormSubmitButton > button {
            background: linear-gradient(135deg, #0a2558 0%, #1d4ed8 100%) !important;
            color: #ffffff !important;
            border: 1px solid #b4922a !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            padding: 0.6rem 1.2rem !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 6px 16px rgba(29, 78, 216, 0.22) !important;
        }
        .stButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 10px 22px rgba(29, 78, 216, 0.32) !important;
        }
        .lq-footer {
            margin-top: 28px;
            padding-top: 14px;
            border-top: 1px solid #e2e8f0;
            text-align: center;
            color: #475569;
            font-size: 12.5px;
        }
        .lq-footer-tagline {
            color: #0a2558;
            font-weight: 700;
            letter-spacing: 0.06em;
            font-size: 11.5px;
            margin-bottom: 4px;
        }
        @media (max-width: 768px) {
            .lq-brand-panel {
                min-height: auto;
                padding: 24px 20px;
            }
            .lq-brand-title {
                font-size: 26px;
            }
            .lq-pillars-grid {
                grid-template-columns: 1fr;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def require_user_id_password_login() -> str:
    """
    Renders a premium two-column LEO QUANTA User Access page (Login & Register New User)
    and returns the authenticated User ID.
    """
    if st.session_state.get("lq_authenticated") and st.session_state.get("lq_active_user"):
        return str(st.session_state["lq_active_user"])

    _inject_fintech_auth_css()

    left_col, right_col = st.columns([1.15, 1.0], gap="large")

    with left_col:
        st.markdown(
            """
            <div class="lq-brand-panel">
                <div class="lq-brand-badge">⚡ LEO QUANTA • INSTITUTIONAL ALGO SUITE</div>
                <h1 class="lq-brand-title">TRADE SMARTER.<br><span class="lq-gold-accent">TRADE WITH DISCIPLINE.</span></h1>
                <p class="lq-brand-sub">Intelligent Trading. Automated Execution. Capital Protection.</p>
                <div class="lq-market-strip">
                    <div class="lq-market-chip"><span class="lq-bull">▲ BULL BREAKOUT</span> • Precision Momentum</div>
                    <div class="lq-market-chip"><span class="lq-bear">▼ BEAR REJECTION</span> • Risk-Controlled Exits</div>
                </div>
                <div class="lq-pillars-grid">
                    <div class="lq-pillar-card">
                        <div class="lq-pillar-num">PRINCIPLE 01</div>
                        <div class="lq-pillar-name">Trade Less.</div>
                    </div>
                    <div class="lq-pillar-card">
                        <div class="lq-pillar-num">PRINCIPLE 02</div>
                        <div class="lq-pillar-name">Wait More.</div>
                    </div>
                    <div class="lq-pillar-card">
                        <div class="lq-pillar-num">PRINCIPLE 03</div>
                        <div class="lq-pillar-name">Protect Capital.</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown(
            """
            <div class="lq-auth-card">
                <div class="lq-auth-header">
                    <span style="font-weight:800;color:#0a2558;letter-spacing:0.04em;">LEO QUANTA</span>
                    <span class="lq-lock-pill">🔒 SECURE ACCESS</span>
                </div>
                <div class="lq-auth-heading">Welcome Back!</div>
                <div class="lq-auth-sub">Access your intelligent trading dashboard.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_login, tab_register = st.tabs(["🔑 Login", "📝 Register New User"])

        with tab_login:
            with st.form("lq_user_login_form", clear_on_submit=False):
                in_user = st.text_input("User ID", value="", placeholder="Enter your User ID")
                in_pass = st.text_input("Password", value="", type="password", placeholder="Enter your Password")
                remember_me = st.checkbox("Keep session active on this device", value=True)
                login_btn = st.form_submit_button("LOGIN", use_container_width=True)

            if login_btn:
                with st.spinner("Authenticating credentials..."):
                    ok = verify_user_login(in_user, in_pass)
                if ok:
                    st.session_state["lq_remember_me"] = bool(remember_me)
                    _complete_login(in_user.strip())
                else:
                    st.error("Invalid User ID or Password. Switch to 'Register New User' if you are new.")

        with tab_register:
            with st.form("lq_user_register_form", clear_on_submit=True):
                reg_user = st.text_input("New User ID", value="", placeholder="Choose a User ID (min 3 chars)")
                reg_pass = st.text_input("New Password", value="", type="password", placeholder="Choose a Password (min 6 chars)")
                reg_pass2 = st.text_input("Confirm Password", value="", type="password", placeholder="Re-enter Password")
                reg_btn = st.form_submit_button("CREATE ACCOUNT", use_container_width=True)

            if reg_btn:
                with st.spinner("Creating account..."):
                    ok, msg = register_new_user(reg_user, reg_pass, reg_pass2)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

    st.markdown(
        """
        <div class="lq-footer">
            <div class="lq-footer-tagline">TRADE LESS • WAIT MORE • PROTECT CAPITAL</div>
            <div>LEO QUANTA | Intelligent Trading Ecosystem • © 2026 LEO QUANTA. All rights reserved.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.stop()


def render_dhan_connection_page(active_user: str, dhan_client_fn, fund_limits_fn) -> tuple[str, str, str]:
    """
    Dedicated post-login page: CONNECT YOUR DHAN ACCOUNT.
    Verifies connection via dhan_client_fn + fund_limits_fn before marking connected.
    Returns (dhan_client_id, dhan_access_token, proxy_url).
    """
    _inject_fintech_auth_css()
    session_info = get_user_dhan_session(active_user)

    st.markdown(
        """
        <div class="lq-brand-panel" style="min-height:auto;padding:26px 30px;margin-bottom:20px;">
            <div class="lq-brand-badge">🔗 DHANHQ GATEWAY VERIFICATION</div>
            <h2 class="lq-brand-title" style="font-size:28px;margin-bottom:6px;">
                CONNECT YOUR <span class="lq-gold-accent">DHAN ACCOUNT</span>
            </h2>
            <p class="lq-brand-sub" style="margin-bottom:0;">
                Connect your trading account to activate live market data, capital information and automated scanning.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if session_info["token_expired"]:
        st.warning("Your 24-hour DhanHQ session token has expired. Enter a fresh token below to reconnect.")

    with st.container():
        st.markdown('<div class="lq-auth-card">', unsafe_allow_html=True)
        with st.form("lq_dhan_connect_form", clear_on_submit=False):
            c_id = st.text_input(
                "Dhan Client ID",
                value=session_info["dhan_client_id"],
                placeholder="Enter Dhan Client ID",
            )
            c_tok = st.text_input(
                "Dhan 24-Hour Access Token",
                value=session_info["dhan_access_token"],
                type="password",
                placeholder="Enter your 24-Hour Access Token",
            )
            c_pxy = st.text_input(
                "TrueIP Proxy URL",
                value=session_info["proxy_url"],
                placeholder="http://username:password@host:port",
            )
            connect_btn = st.form_submit_button("CONNECT DHAN ACCOUNT", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    if connect_btn:
        clean_id = (c_id or "").strip()
        clean_tok = (c_tok or "").strip()
        clean_pxy = (c_pxy or "").strip()

        if not clean_id:
            st.error("Please enter a valid Dhan Client ID.")
            st.stop()
        if not clean_tok:
            st.error("Please enter your Dhan 24-Hour Access Token.")
            st.stop()
        if not clean_pxy:
            st.error("Please enter a valid TrueIP Proxy URL.")
            st.stop()

        apply_proxy_env(clean_pxy)

        with st.spinner("Verifying DhanHQ connection and static IP routing..."):
            try:
                client = dhan_client_fn(clean_id, clean_tok)
                avail_bal, utilized_amt, raw_resp = fund_limits_fn(client)
                is_valid = (
                    isinstance(raw_resp, dict) and raw_resp.get("status") == "success"
                ) or (avail_bal is not None and float(avail_bal) >= 0)
                if not is_valid:
                    raise RuntimeError("DhanHQ profile/fund check did not return a valid active status.")
            except Exception as exc:
                save_user_dhan_connection(active_user, clean_id, clean_tok, clean_pxy, verified=False)
                st.error(f"Connection verification failed. Please check your Client ID, Access Token, or Proxy URL. ({type(exc).__name__})")
                st.stop()

        save_user_dhan_connection(active_user, clean_id, clean_tok, clean_pxy, verified=True)
        st.session_state["lq_force_dhan_page"] = False
        st.session_state["lq_dhan_just_connected"] = True
        st.success("DHAN ACCOUNT CONNECTED SUCCESSFULLY")
        st.rerun()

    st.markdown(
        """
        <div class="lq-footer">
            <div class="lq-footer-tagline">TRADE LESS • WAIT MORE • PROTECT CAPITAL</div>
            <div>LEO QUANTA | Intelligent Trading Ecosystem • © 2026 LEO QUANTA. All rights reserved.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.stop()
