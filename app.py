from datetime import datetime, timedelta

to_date = datetime.now().strftime("%Y-%m-%d")
from_date = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

resp = dhan.historical_daily_data(
    security_id="13",
    exchange_segment="IDX_I",
    instrument_type="INDEX",
    from_date=from_date,
    to_date=to_date,
)

if (
    isinstance(resp, dict)
    and resp.get("status") == "success"
    and resp.get("data", {}).get("close")
):
  prev_close = float(resp["data"]["close"][-1])
else:
  st.warning(
      "Could not auto-fetch NIFTY previous close (weekend/holiday). Enter"
      " manually:"
  )
  prev_close = st.number_input("NIFTY Previous Close", value=24500.0, step=0.05)
