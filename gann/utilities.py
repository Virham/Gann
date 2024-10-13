from .trade_condition import TradeCondition
from .trading_result import TradingResult
from .position import Position
from datetime import datetime
from typing import Callable, List
from .asset import Asset
import pandas as pd
import requests
import copy
import os
import re


trading_cache = os.path.join(os.path.expanduser("~"), ".trading_cache")

_timeframe_suffixes = {'m': 1, 'h': 60, 'd': 60 * 24, 'mo': 60 * 24 * 30}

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

def date_parser(date : str) -> datetime:
    formats = ["%Y-%m-%d", "%y-%m-%d", "%Y-%m-%d %H:%M", "%y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%y-%m-%d %H:%M:%S"]
    if isinstance(date, datetime):
        return date

    for frmt in formats:
        try:
            return datetime.strptime(date, frmt)
        except ValueError:
            pass
    raise ValueError("time format incorrect")


def parse_timeframe(timeframe):
    pattern = r'^(\d+)([a-zA-Z]+)$'
    
    match = re.match(pattern, timeframe)
    
    if not match:
        raise ValueError(f"Invalid format: '{timeframe}'")
    
    # Extract the number and suffix
    number = int(match.group(1))
    suffix = match.group(2)
    
    # Check if the suffix is valid
    if suffix not in _timeframe_suffixes:
        raise ValueError(f"Invalid suffix: '{suffix}'")
    
    return number * _timeframe_suffixes[suffix]


def parse_path(path):
    try:
        symbol, timeframe, start, end = path.strip(".csv").split(" ")

        start = datetime.strptime(start, "%Y-%m-%d-%H-%M")
        end = datetime.strptime(end, "%Y-%m-%d-%H-%M")

        return symbol, timeframe, start, end
    except ValueError as e:
        return "", "", "", ""

def get_name(path):
    return path.split(" ")[0].split("/")[-1]

def no_requirement(positions : List[Position]):
    return positions


def _calculate_commission(trade : Position, trade_condition: TradeCondition, selling):
    if selling and not trade_condition.round_trip:
        return 0

    if not trade_condition.percentage:
        return max(trade_condition.minimum_commission, trade_condition.commission * trade.volume)

    price = trade.sell_price if selling else trade.buy_price
    return max(trade_condition.minimum_commission, price * trade.volume * trade_condition.commission)


def _sell_trade(trade : Position, trade_condition: TradeCondition):
    gain = trade.signed_size() * trade.sell_price / trade.buy_price
    gain -= _calculate_commission(trade, trade_condition, selling=True)

    return gain


def _buy_trade(trade : Position, trade_condition: TradeCondition):
    return trade.signed_size() + _calculate_commission(trade, trade_condition, selling=False)


def run_conditions(trading_result : TradingResult, account: str, trade_condition: TradeCondition=None, trade_requirement : Callable=None):
    if trade_requirement is None:
        trade_requirement = no_requirement

    if trade_condition is None:
        trade_condition = trading_result.trade_conditions[account]
    
    trades = copy.deepcopy(trading_result.get_transaction_history(account))

    liquidity = trading_result.history[account][0]
    hist = [liquidity]

    transaction_history = []
    active_trades = []

    i = 0    
    while i < len(trades):
        new_trades = []
        for j in range(i, len(trades)):
            if trades[j].buy_tick == i:
                new_trades.append(trades[j])
            else:
                break
        i = j + 1

        for pos in trade_requirement(new_trades):
            liquidity -= _buy_trade(pos)
            active_trades.append(pos)


    #     for trade in active_trades.copy(): # selling all old positions
    #         if trade.sell_tick == i:
    #             liquidity += _sell_trade(trade)
    #             active_trades.remove(trade)

    #     new_trades = {}
    #     for j in range(i, len(trades)):
    #         if trades[j].buy_tick == i:
    #             trade = trades[j]
    #             new_trades[trade.asset.name]
    #             new_trades.append(trades[j])
    #         else:
    #             i = j
    #             break

    return TradingResult(timestamps=trading_result.timestamps, history={account: hist}, transaction_history={account: transaction_history}, assets=trading_result.assets, accounts=[account], lookup_path=trading_result.lookup_path, load_assets=trading_result.load_assets)
