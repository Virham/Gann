from gann.asset import Asset
import yfinance as yf
import pandas as pd
import requests
import os


trading_cache = os.path.join(os.path.expanduser("~"), ".trading_cache")
HOST = os.getenv("HOST")

def add_file_to_cache(path, timeframe):
    name = path.strip(".csv").split("/")[-1]
    print(name)
    asset = Asset(path)

    start = asset.start.strftime("%Y-%m-%d-%H-%M")
    end = asset.end.strftime("%Y-%m-%d-%H-%M")

    p = f"{trading_cache}/{name} {timeframe} {start} {end}.csv"
    asset.path = p
    if os.path.exists(p):
        return
    asset.save()
    return asset


def yfinance_download(ticker, timeframe="1d", period="max"):
    data = yf.download(ticker, interval=timeframe, period=period)
    data.reset_index(inplace=True)

    if "Date" in data:
        data.rename(columns={"Date": "Datetime"}, inplace=True)
    
    path = f"{trading_cache}/{ticker}.csv"
    data.to_csv(path, index=False)
    asset = add_file_to_cache(path, timeframe)
    os.remove(path)

    return asset


def upload_file(path, symbol, timeframe):
    data = pd.read_csv(path)

    with open(path, "r") as f:
        file = f.read()

    arguments = {
        "timeframe": timeframe,
        "asset": symbol,
        "file": file
    }

    response = requests.post(f"http://{HOST}:5000/upload", json=arguments)
    if response.text !=  "sucess":
        print("error: %s" % response.text)
    else:
        print("** UPLOADED %s" % symbol)