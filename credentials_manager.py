import json
import os
import streamlit as st

CREDENTIALS_FILE = "leo_quanta_credentials.json"

DEFAULT_PROXY_HOST = "ipv6-mumbai.trueip.in"
DEFAULT_PROXY_PORT = "11520"
DEFAULT_PROXY_USER = "u1520_2bb8dc27"
DEFAULT_PROXY_PASS = "J9KGQL8RP2AX5Rks"


def _default_proxy_url() -> str:
    return f"http://{DEFAULT_PROXY_USER}:{DEFAULT_PROXY_PASS}@{DEFAULT_PROXY_HOST}:{DEFAULT_PROXY_PORT}"


def load_saved_credentials() -> dict:
    data = {
        "user_id": str(st.secrets.get("AUTH_USER", "") or ""),
        "dhan_client_id": str(st.secrets.get("DHAN_CLIENT_ID", "") or ""),
        "dhan_access_token": str(st.secrets.get("DHAN_ACCESS_TOKEN", "") or ""),
        "proxy_url": str(st.secrets.get("DHAN_PROXY_URL", "") or _default_proxy_url()),
    }

    if os.path.exists(CREDENTIALS_FILE):
        try:
            with open(CREDENTIALS_FILE, "r", encoding="utf-8") as f:
                disk_data = json.load(f)
                if isinstance(disk_data, dict):
                    for k in data:
                        if disk_data.get(k):
                            data[k] = str(disk_data[k])
        except Exception:
            pass

    for k in data:
        ss_key = f"lq_cred_{k}"
        if ss_key in st.session_state and str(st.session_state[ss_key]).strip():
            data[k] = str(st.session_state[ss_key]).strip()

    return data


def save_credentials_to_state_and_file(
    user_id: str,
    dhan_client_id: str,
    dhan_access_token: str,
    proxy_url: str,
) -> dict:
    clean = {
        "user_id": user_id.strip(),
        "dhan_client_id": dhan_client_id.strip(),
        "dhan_access_token": dhan_access_token.strip(),
        "proxy_url": proxy_url.strip(),
    }

    st.session_state["lq_cred_user_id"] = clean["user_id"]
    st.session_state["lq_cred_dhan_client_id"] = clean["dhan_client_id"]
    st.session_state["lq_cred_dhan_access_token"] = clean["dhan_access_token"]
    st.session_state["lq_cred_proxy_url"] = clean["proxy_url"]

    # Also sync common session keys if used elsewhere
    if clean["user_id"]:
        st.session_state["auth_user"] = clean["user_id"]
    if clean["dhan_client_id"]:
        st.session_state["dhan_client_id"] = clean["dhan_client_id"]
    if clean["dhan_access_token"]:
        st.session_state["dhan_access_token"] = clean["dhan_access_token"]
        st.session_state["token_verified"] = True

    try:
        with open(CREDENTIALS_FILE, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=2)
    except Exception:
        pass

    apply_proxy_env(clean["proxy_url"])
    return clean


def apply_proxy_env(proxy_url: str) -> None:
    p = (proxy_url or "").strip()
    if p:
        os.environ["HTTP_PROXY"] = p
        os.environ["HTTPS_PROXY"] = p
        os.environ["http_proxy"] = p
        os.environ["https_proxy"] = p


def render_credentials_panel(expanded_default: bool = True) -> dict:
    current = load_saved_credentials()
    apply_proxy_env(current["proxy_url"])

    with st.expander("🔑 Daily Credentials & Static IP (No Code Edit Needed)", expanded=expanded_default):
        with st.form("lq_credentials_form", clear_on_submit=False):
            user_id_val = st.text_input("User / Trader Name", value=current["user_id"], placeholder="e.g. Siddam Raju")
            client_id_val = st.text_input("Dhan Client ID", value=current["dhan_client_id"], placeholder="Enter Dhan Client ID")
            token_val = st.text_input(
                "Dhan Access Token (24-Hour)",
                value=current["dhan_access_token"],
                type="password",
                placeholder="Paste today's fresh DhanHQ Access Token",
            )
            proxy_val = st.text_input("TrueIP Proxy URL", value=current["proxy_url"])
            submitted = st.form_submit_button("💾 Save & Apply Credentials", use_container_width=True)

        if submitted:
            current = save_credentials_to_state_and_file(user_id_val, client_id_val, token_val, proxy_val)
            st.success("Credentials applied for this session.")

        uploaded = st.file_uploader("Or Upload Saved Credentials JSON", type=["json"], key="lq_cred_upload")
        if uploaded is not None:
            try:
                loaded_json = json.loads(uploaded.getvalue().decode("utf-8"))
                if isinstance(loaded_json, dict):
                    current = save_credentials_to_state_and_file(
                        str(loaded_json.get("user_id", current["user_id"])),
                        str(loaded_json.get("dhan_client_id", current["dhan_client_id"])),
                        str(loaded_json.get("dhan_access_token", current["dhan_access_token"])),
                        str(loaded_json.get("proxy_url", current["proxy_url"])),
                    )
                    st.success("Uploaded JSON credentials applied.")
            except Exception as e:
                st.error(f"Could not read JSON file: {e}")

        st.download_button(
            label="⬇️ Download Credentials Backup (JSON)",
            data=json.dumps(current, indent=2),
            file_name="leo_quanta_credentials.json",
            mime="application/json",
            use_container_width=True,
        )

    return current
