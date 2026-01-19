from flask import Flask, jsonify, render_template, request
import requests
import numpy as np
import time

app = Flask(__name__)

# ----------------------------
# Supported Coins
# ----------------------------
COINS = {
    "bitcoin": "BTCUSDT",
    "ethereum": "ETHUSDT",
    "solana": "SOLUSDT",
    "cardano": "ADAUSDT",
    "dogecoin": "DOGEUSDT"
}

CACHE = {
    "crypto": None,
    "crypto_time": 0,
    "history": {}
}

# ----------------------------
# Helper: Fetch Binance OHLC
# ----------------------------
def fetch_klines(symbol, days):
    key = (symbol, days)
    now = time.time()

    if key in CACHE["history"] and now - CACHE["history"][key]["time"] < 120:
        return CACHE["history"][key]["data"]

    r = requests.get(
        "https://api.binance.com/api/v3/klines",
        params={"symbol": symbol, "interval": "1d", "limit": days},
        timeout=8
    )
    r.raise_for_status()

    data = [(int(k[0]), float(k[4])) for k in r.json()]
    CACHE["history"][key] = {"time": now, "data": data}
    return data

# ----------------------------
# Pages
# ----------------------------
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/milestone1")
def milestone1():
    return render_template("milestone1.html")

@app.route("/milestone2")
def milestone2():
    return render_template("milestone2.html")

# ----------------------------
# Milestone 1 API
# ----------------------------
@app.route("/api/crypto")
def api_crypto():
    now = time.time()
    if CACHE["crypto"] and now - CACHE["crypto_time"] < 120:
        return jsonify(CACHE["crypto"])

    out = []
    for coin, symbol in COINS.items():
        r = requests.get(
            "https://api.binance.com/api/v3/ticker/24hr",
            params={"symbol": symbol},
            timeout=6
        )
        j = r.json()
        out.append({
            "name": coin,
            "symbol": symbol.replace("USDT", ""),
            "current_price": float(j["lastPrice"]),
            "price_change_percentage_24h": float(j["priceChangePercent"]),
            "total_volume": float(j["volume"])
        })

    CACHE["crypto"] = out
    CACHE["crypto_time"] = now
    return jsonify(out)

@app.route("/api/history")
def api_history():
    coin = request.args.get("coin", "bitcoin")
    days = int(request.args.get("days", 7))
    return jsonify(fetch_klines(COINS[coin], days))

# ----------------------------
# Milestone 2 API
# ----------------------------
@app.route("/api/metrics")
def api_metrics():
    days = int(request.args.get("days", 30))
    if days not in (30, 90, 365):
        days = 30

    bench = fetch_klines(COINS["bitcoin"], days)
    bench_returns = np.diff(np.log([p[1] for p in bench]))

    result = []
    for coin, symbol in COINS.items():
        data = fetch_klines(symbol, days)
        prices = np.array([p[1] for p in data])
        returns = np.diff(np.log(prices))

        vol = np.std(returns) * np.sqrt(365)
        sharpe = np.mean(returns) / (np.std(returns) + 1e-9)
        beta = np.cov(returns, bench_returns)[0][1] / (np.var(bench_returns) + 1e-9)
        var = np.percentile(returns, 5)

        result.append({
            "coin": coin,
            "volatility": round(vol * 100, 2),
            "sharpe": round(sharpe, 2),
            "beta": round(beta, 2),
            "var": round(var * 100, 2)
        })

    return jsonify(result)

# ----------------------------
# Run Flask App
# ----------------------------
if __name__ == "__main__":
    app.run(debug=True)
