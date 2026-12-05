import os
import io
import zipfile
import calendar
import streamlit as st
import cloudinary
import cloudinary.uploader
cloudinary.config(
    cloud_name=st.secrets["CLOUDINARY_CLOUD_NAME"],
    api_key=st.secrets["CLOUDINARY_API_KEY"],
    api_secret=st.secrets["CLOUDINARY_API_SECRET"],
    secure=True,
)
import pandas as pd
import mysql.connector
from PIL import Image

st.set_page_config(page_title="ICT Trade Journal", page_icon="U0001F6F9", layout="wide")
if "unlocked" not in st.session_state:
    st.session_state.unlocked = False

if not st.session_state.unlocked:
    st.subheader("Private Access")
    pin = st.text_input("Enter 4-Digit PIN:", type="password", max_chars=4)
    if st.button("Unlock Journal"):
        try:
            real_pin = st.secrets["APP_PIN"]
        except Exception:
            real_pin = "2026"
        if pin == real_pin:
            st.session_state.unlocked = True
            st.rerun()
        else:
            st.error("Incorrect PIN")
    st.stop()
    
st.title(" ICT Trade & chart journal")

SCREENSHOT_DIR = "journal_screenshot"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

def get_connection():
    try:
        return mysql.connector.connect(
            host=st.secrets["DB_HOST"],
            port=int(st.secrets["DB_PORT"]),
            user=st.secrets["DB_USER"],
            password=st.secrets["DB_PASSWORD"],
            database=st.secrets["DB_NAME"],
            ssl_verify_cert=False
  )          
    except Exception:
        return mysql.connector.connect(
            host="localhost",
            user="root",
            password="Kabir7407@",
            database="ict_real_edge_2026"
      )      


conn = get_connection()
df = pd.read_sql("SELECT * FROM real_trades ORDER BY trade_id DESC;",conn)
conn.close()

def calc_stats(sub_df):
    count = len(sub_df)
    wins = len(sub_df[sub_df["result"] == "WIN"])
    wr= round((wins / count) * 100, 1) if count > 0 else 0.0
    gross_profit = round(sub_df[sub_df["net_pnl"] > 0]["net_pnl"].sum(), 2)
    gross_loss = round(sub_df[sub_df["net_pnl"] < 0]["net_pnl"].sum(), 2)
    net_pnl = round(sub_df["net_pnl"].sum(), 2) 
    rr = round(sub_df["rr"].mean(), 2) if count > 0 else 0.0
    return count, wr, gross_profit, gross_loss, net_pnl, rr

taken_df = df[df["execution"] == "TAKEN"]
missed_df = df[df["execution"] == "MISSED"]

t_count, t_wr, t_prof, t_loss, t_pnl, t_rr = calc_stats(taken_df)
m_count, m_wr, m_prof, m_loss, m_pnl, m_rr = calc_stats(missed_df)

st.markdown("#### Taken Trades Perfomance")
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Taken Trades", t_count)
k2.metric("Taken Win Rate", f"{t_wr}%")
k3.metric("Total Profit", f"${t_prof}")
k4.metric("Total Loss", f"${t_loss}")
k5.metric("Taken Net PnL", f"${t_pnl}")
k6.metric("Taken Avg R:R", f"{t_rr}R")

st.markdown("#### Missed Setups Perfomance")
m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric("Missed Setups", m_count)
m2.metric("Missed Win Rate", f"{m_wr}%")
m3.metric("Total Profit", f"${m_prof}")
m4.metric("Total Loss", f"${m_loss}")
m5.metric("Missed Net PnL", f"${m_pnl}")
m6.metric("Missed Avg R:R", f"{m_rr}R")
st.divider()
tab1, tab2, tab3 = st.tabs(["Compare Charts","Log New Trade", "Journal, Stats & Backup"])
with tab3:
        with st.expander("Daily, Weekly & Monthly Totals (Taken vs. Missed"):
            df["dt"] = pd.to_datetime(df["trade_date"], format="%d/%m/%Y", errors="coerce")
            valid_df = df.dropna(subset=["dt"]).copy()
            valid_df["Day"] = valid_df["dt"].dt.strftime("%Y_%m_%d (%a0")
            valid_df["Week"] = valid_df["dt"].dt.to_period("W").astype(str)
            valid_df["Month"] = valid_df["dt"].dt.to_period("M").astype(str)

            period_choice = st.radio("View totals by :", ["Day", "Week", "Month"], horizontal=True)

            valid_df["Is_Win"] = (valid_df["result"] == "WIN").astype(int)
            valid_df["Profit_Only"] = valid_df["net_pnl"].clip(lower=0)
            valid_df["Loss_Only"] = valid_df["net_pnl"].clip(upper=0)

            grp = valid_df.groupby([period_choice, "execution"], as_index=False)
            summary = grp[["trade_id"]].count().rename(columns={"trade_id": "Trades"})
            summary["Wins"] = grp["Is_Win"].sum()["Is_Win"]
            summary["Total_Profit"] = grp["Profit_Only"].sum()["Profit_Only"].round(2)
            summary["Total_Loss"] = grp["Loss_Only"].sum()["Loss_Only"].round(2)
            summary["Net_PnL"] = grp["net_pnl"].sum()["net_pnl"].round(2)
            summary["Avg_RR"] = grp["rr"].mean()["rr"].round(2)
            summary["Win_Rate"] = round((summary["Wins"] / summary["Trades"]) * 100, 1)
            summary = summary.sort_values(by=period_choice, ascending=False)
            st.dataframe(summary, use_container_width=True)
                    
            summary["Win_Rate_%"] = round((summary["Wins"] / summary["Trades"]) * 100, 1)
            st.dataframe(summary, use_container_width=True)  
            
        with st.expander("Monthly PnL & Trade Calendar (Mon-Fri + Week Total)", expanded=True):
             cal_mode = st.radio("Calender Filter:", ["TAKEN", "MISSED"], horizontal=True, key="cal_exec_filter")
             cal_df = df[df["execution"].astype(str).str.strip().str.upper() == cal_mode].copy()
             cal_df["dt"] = pd.to_datetime(cal_df["trade_date"], format="%d/%m/%Y", errors="coerce")
             cal_df = cal_df.dropna(subset=["dt"])

             c_col1, c_col2 = st.columns(2)
             sel_year = c_col1.selectbox("Year", [2026, 2025], index=0, key="cal_year")
             sel_month = c_col2.selectbox("Month", list(range(1, 13)), index=11, format_func=lambda m: calendar.month_name[m], key="cal_month")

             month_df = cal_df[(cal_df["dt"].dt.year == sel_year) & (cal_df["dt"].dt.month == sel_month)]
             daily_pnl = month_df.groupby(month_df["dt"].dt.day)["net_pnl"].sum().to_dict()
             daily_cnt = month_df.groupby(month_df["dt"].dt.day)["trade_id"].count().to_dict()

             headers = ["Mon", "Tue", "Wen", "Thu", "Fri", "Week Total"]
             h_cols = st.columns(6)
             for idx, h in enumerate(headers):
                 h_cols[idx].markdown(f"**{h}**")

             for week in calendar.monthcalendar(sel_year, sel_month):
                 work_week = week[:5]
                 if all(d == 0 for d in work_week):
                     continue
                 cols = st.columns(6)
                 wk_pnl = 0.0
                 wk_trades = 0
                 for d_idx, day_num in enumerate(work_week):
                        if day_num == 0:
                            cols[d_idx].markdown("-")
                        else:
                            pnl = round(daily_pnl.get(day_num, 0.0), 2)
                            cnt = int(daily_cnt.get(day_num, 0))
                            wk_pnl += pnl
                            wk_trades += cnt
                            if cnt == 0:
                                cols[d_idx].info(f"**{day_num}**\n\n$0")
                            elif pnl >= 0:
                                cols[d_idx].success(f"**{day_num}**\n\n-${pnl}\n({cnt}t)")
                            else:
                                cols[d_idx].error(f"**{day_num}**\n\n-${abs(pnl)}\n({cnt}t)")
                                
                 wk_pnl = round(wk_pnl, 2)
                 if wk_trades == 0:
                     cols[5].info("WK: $0\n\n(0t)")
                 elif wk_pnl >= 0:
                     cols[5].success(f"**+${wk_pnl}**\n\n{wk_trades}t)")
                 else:
                     cols[5].error(f"**_${abs(wk_pnl)}**\n\n({wk_trades}t")
        st.divider()                                
        
        st.subheader(f"Journaled Trades ({len(df)} total)")
        st.dataframe(df, use_container_width=True)
        zip_buffer =io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("ict_real_trades_backup.csv", df.to_csv(index=False))
            if os.path.exists(SCREENSHOT_DIR):
                for fname in os.listdir(SCREENSHOT_DIR):
                    fpath = os.path.join(SCREENSHOT_DIR, fname)
                    if os.path.isfile(fpath):
                         zf.write(fpath, arcname=os.path.join(SCREENSHOT_DIR, fname))

                     
        st.download_button(
          "Download Complete Backup (.ZIP - Trades + Charts)",
          data=zip_buffer.getvalue(),
          file_name="ict_full_journal_backup.zip",
          mime="application/zip",
     )   

        st.divider()
with tab1:        
    st.subheader(" Compare Journal Entry vs. Chart Screenshot")

    df["label"] = (
        "#" + df["trade_id"].astype(str)
        + " | " + df["trade_date"].astype(str)
        + " | " + df["pair"].astype(str)
        + " | " + df["session"].astype(str)
        + " | " + df["result"].astype(str) + ")"
     )

    picked = st.selectbox("select a trade to inspect:", df["label"])
    trade = df[df["label"] == picked].iloc[0]

    left_col, right_col = st.columns([1, 1.4])

    with left_col:
        st.markdown("### What You Journaled")
        st.write(f"**Date:** {trade['trade_date']}")
        st.write(f"**Pair & Session:** {trade['pair']} - {trade['session']}")
        st.write(f"**Execution & Bias:** {trade['execution']} ({trade['bias']}")
        st.write(f"**Midnight Open:** {trade['midnight_open']}")
        st.write(f"**NDOG Position:** {trade['ndog_position']}")
        st.write(f"**R:R & Result:** {trade['rr']}R - {trade['result']} (${trade['net_pnl']})")
        st.markdown("**Trade Notes & Confluences:**")
        note_text = trade.get("trade_notes")
        current_note = ""if pd.isna(note_text) else str(note_text)
        updated_note = st.text_area("Write or edit notes:", value=current_note, height=260, key=f"note_{trade['trade_id']}")
        if st.button("Save Note", key=f"save_note_{trade['trade_id']}"):
           conn = get_connection()
           cursor = conn.cursor()
           cursor.execute("UPDATE real_trades SET trade_notes=%s WHERE trade_id=%s", (updated_note.strip(), int(trade["trade_id"])))
           conn.commit()
           conn.close()
           st.success("Note saved!")
           st.rerun()

    with right_col:
        st.markdown("### TradingView Chart Screenshot")
        uploaded = st.file_uploader("Upload or Replace chart (PNG / JPG)", type=["png", "jpg", "jpeg"])

        if uploaded is not None:
            cloudinary.config(
                cloud_name=st.secrets["CLOUDINARY_CLOUD_NAME"],
                api_key=st.secrets["CLOUDINARY_API_KEY"],
                api_secrets=st.secrets["CLOUDINARY_API_SECRET"],
                secure=True
            )
            res = cloudinary.uploader.upload(uploaded, folder="ict_journal_charts")
            sav_path = res["secure_url"]
             

            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE real_trades SET screenshot_path = %s WHERE trade_id = %s", (res["secure_url"], int(trade["trade_id"])))
            conn.commit()
            conn.close()

            st.success("Screenshot saved and linked to MySQL!")
            st.image(res["secure_url"], use_container_width=True)
        elif pd.notna(trade["screenshot_path"]) and (str(trade["screenshot_path"]).startswith("http") or os.path.exists(str(trade["screenshot_path"]))): 
            st.image(str(trade["screenshot_path"]), use_container_width=True)
        else:
            st.info("No screenshot linked yet.Upload one above to view it side_by_side.")

                 
    st.divider()
with tab2:    
    with st.expander("+ Log a New Trade + Screenshot"):
         with st.form("new_trade_form", clear_on_submit=True):
              c1, c2,c3 = st.columns(3)
              t_date = c1.text_input("Trade Date (DD/MM/YYYY)", placeholder="02/12/2026")
              pair = c2.selectbox("pair", ["NASDAQ", "S&P 500", "EURUSD", "GBPUSD", "XAUUSD"])
              session = c3.selectbox("session", ["ASIAN", "LONDON", "NY AM", "NY PM"])

              c4, c5, c6 = st.columns(3)
              execution = c4.selectbox("Execution", ["TAKEN", "MISSED"])
              bias = c5.selectbox("Bias", ["LONG", "SHORT"])
              mo_pos = c6.selectbox("Midnight Open", ["PRICE ABOVE MO", "PRICE BELOW MO", "NoMO"])

              c7, c8, c9, c10 = st.columns(4)
              ndog_pos = c7.selectbox("NDOG Position", ["ABOVE NDOG", "BELOW NDOG", "NO NDOG"])
              rr = c8.number_input("R:R", min_value=0.0, step=0.5, value=2.0)
              result = c9.selectbox("Result", ["WIN", "LOSS", "B.E"])
              net_pnl = c10.number_input("Net PnL ($)", step=1.0, value=0.0)

              new_shot = st.file_uploader("Attach Chart Screenshot (Optional)", type=["png", "jpg", "jpeg"])
              submitted = st.form_submit_button("Save Trade to MySQL")
              if submitted:
                  if not t_date.strip():
                      st.error("Please enter a Trade Date (DD/MM/YYYY) before saving.")
                  else:
                      shot_path = None
                      if new_shot is not None:
                          cloudinary.config(
                              cloud_name=st.secrets["CLOUD_NAME"],
                              api_key=st.secrets["CLOUD_API_KEY"],
                              api_secret=st.secrets["CLOUD_API_SECRET"],
                              secure=True
                          )
                          res = cloudinary.uploader.upload(new_shot, folder="ict_journal_chart")
                          shot_path = res["secure_url"]
                          

                      conn = get_connection()                 
                      cursor = conn.cursor()
                      sql = """
                           INSERT INTO real_trades
                           (trade_date, pair, session, execution, bias, midnight_open, ndog_position, rr, result, net_pnl, screenshot_path)
                           Values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                           """
                      vals = (t_date.strip(), pair, session, execution, bias, mo_pos, ndog_pos, rr, result, net_pnl, shot_path)
                      cursor.execute(sql, vals)
                      conn.commit()
                      conn.close()

                      st.success("Trade saved to MySQL!Refeshing journal...")
                      st.rerun()
    with st.expander("Edit or Delete an Existing Trade"):
               edit_pick = st.selectbox("Select trade to edit:", df["label"], key="edit_trade_box")
               e_row = df[df["label"] == edit_pick].iloc[0]

               with st.form("edit_trade_form"):
                   ec1, ec2, ec3, = st.columns(3)
                   e_date = ec1.text_input("Trade Date", value=str(e_row["trade_date"]))
                   e_exec = ec2.selectbox("Execution", ["TAKEN", "MISSED"], index=0 if str(e_row["execution"]).strip().upper() == "TAKEN" else 1)
                   e_res = ec3.selectbox("Result", ["WIN", "LOSS"], index=0 if str(e_row["result"]).strip().upper() == "WIN" else 1)

                   ec4, ec5 = st.columns(2)
                   e_rr = ec4.number_input("R:R", value=float(e_row["rr"]), step=0.5)
                   e_pnl = ec3.number_input("Net PnL ($)", value=float(e_row["net_pnl"]), step=1.0)

                   b1,b2 = st.columns(2)
                   update_btn = b1.form_submit_button("Update Trade")
                   delete_btn = b2.form_submit_button("Delete Trade")

               if update_btn:
                    conn = get_connection()
                    cursor = conn.cursor()
                    sql = "UPDATE real_trade SET trade_date=%s, execution=%s, result=%s, rr=%s, net_pnl=%s WHERE trade_id=%s"
                    cursor.execute(sql, (e_date.stip(), e_exec, e_res, e_rr, e_pnl, int(e_row["trade_id"])))
                    conn.commit()
                    conn.close()
                    st.success("Trade updated!")
                    st.rerun()

               if delete_btn:
                    conn = get_connection()
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM real_trades WHERE trade_id=%s", (int(e_row["trade_id"]),))
                    conn.commit()
                    conn.close()
                    st.warning("Trade deleted!")
                    st.rerun()
                                                                                           
                                         

             
    

            
