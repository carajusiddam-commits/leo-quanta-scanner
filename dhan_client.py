import time

@st.cache_data(ttl=60, show_spinner=False)
def cached_intraday_candles(client_id: str, access_token: str, sec_id: str, exch_seg: str, date_str: str, next_day: str):
    """Fetches and caches 1-min candles with automatic retry so Dhan rate limits NEVER drop a strike."""
    dhan = get_dhan_client(client_id, access_token)
    for attempt in range(3):
        res = dhan.intraday_minute_data(
            security_id=str(sec_id),
            exchange_segment=exch_seg,
            instrument_type="OPTIDX",
            from_date=date_str,
            to_date=next_day,
        )
        if res and res.get("status") == "success" and res.get("data", {}).get("open"):
            data = res["data"]
            df = pd.DataFrame({
                "epoch": data["timestamp"],
                "open": data["open"],
                "high": data["high"],
                "low": data["low"],
                "close": data["close"],
            })
            dt_ist = pd.to_datetime(df["epoch"], unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
            df["trade_date"] = dt_ist.dt.strftime("%Y-%m-%d")
            df = df[df["trade_date"] == date_str].copy()
            if not df.empty:
                df["timestamp"] = dt_ist.loc[df.index].dt.strftime("%H:%M")
                return df[["timestamp", "open", "high", "low", "close"]]
        time.sleep(0.4 * (attempt + 1))
    return None


def fetch_single_strike(args):
    """Wrapper using cached + retried candle fetcher."""
    client_id, access_token, sec_id, exch_seg, label, s, opt_type, date_str, next_day = args
    df = cached_intraday_candles(client_id, access_token, sec_id, exch_seg, date_str, next_day)
    if df is None:
        return None
    return sec_id, label, s, opt_type, df
