import os, sys, requests
import pandas as pd
import yfinance as yf

DMA = 10
ONLY_FRESH_CROSS = False   # True: alert only on the day the close first falls below the 10DMA
SEND_ALL_CLEAR = True     # True: also send a "no exits today" message

with open("watchlist.txt") as f:
    tickers = [l.strip() for l in f if l.strip() and not l.startswith("#")]

alerts, issues = [], []
for t in tickers:
    try:
        h = yf.Ticker(t).history(period="3mo", auto_adjust=False)
        c = h["Close"].dropna()
        if len(c) < DMA + 1:
            issues.append(f"{t}: not enough data"); continue
        c.index = c.index.tz_localize(None).normalize()
        dma = c.rolling(DMA).mean()
        last, last_dma = c.iloc[-1], dma.iloc[-1]
        prev, prev_dma = c.iloc[-2], dma.iloc[-2]

        if (pd.Timestamp.now().normalize() - c.index[-1]).days > 4:
            issues.append(f"{t}: stale data (last bar {c.index[-1].date()})"); continue

        below = last < last_dma
        fresh = below and prev >= prev_dma
        if below and (fresh or not ONLY_FRESH_CROSS):
            alerts.append(f"{t}: close {last:.2f} < 10DMA {last_dma:.2f} "
                          f"({(last/last_dma-1)*100:.1f}%)")
    except Exception as e:
        issues.append(f"{t}: error {type(e).__name__}")

def notify(title, body, priority="default", tags=""):
    topic = os.environ["NTFY_TOPIC"]
    requests.post(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"),
                  headers={"Title": title, "Priority": priority, "Tags": tags}, timeout=20)

if alerts:
    body = "\n".join(alerts) + ("\n\nIssues:\n" + "\n".join(issues) if issues else "")
    notify("EXIT signal: close below 10DMA", body, priority="high", tags="warning")
elif SEND_ALL_CLEAR:
    notify("No exit signals", f"{len(tickers)} stocks checked, all above 10DMA.")
if issues and not alerts:
    notify("Exit check: data issues", "\n".join(issues), tags="grey_question")
print("Alerts:", alerts, "\nIssues:", issues)
