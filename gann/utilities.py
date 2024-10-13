from .trade_condition import TradeCondition
from .trading_result import TradingResult
from .position import Position
from .cash_block import CashBlock
from datetime import datetime
from typing import Callable, List
from .asset import Asset, FakeAsset
from .account import DemoAccount
import pandas as pd
from rich.progress import Progress, TimeElapsedColumn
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

def no_requirement(positions : List[Position], block: CashBlock):
    return positions


class PriceObj:
    def __init__(self):
        self.price = 0


def run_conditions(trading_result : TradingResult, account: str, trade_condition: TradeCondition=None, trade_requirement : Callable=None, liquidity: float = 0):
    print("** Running conditions")
    if trade_requirement is None:
        trade_requirement = no_requirement

    if trade_condition is None:
        trade_condition = trading_result.trade_conditions[account]

    trades = copy.deepcopy(trading_result.get_transaction_history(account))
    block = CashBlock(liquidity if liquidity else trading_result.history[account][0], trade_condition=trade_condition)

    hist = []

    transaction_history = []
    active_trades = []

    i = 0

    if not len(trades):
        return trading_result

    for pos in trades:
        if not isinstance(pos.asset, str):
            continue

        pos.asset = PriceObj()

    with Progress(*Progress.get_default_columns(), TimeElapsedColumn()) as progress:
        task = progress.add_task("[blue]Running conditions", total=len(trading_result.timestamps))
        for timestamp in range(len(trading_result.timestamps)):
            progress.update(task, advance=1)
            new_trades = []

            for j in range(i, len(trades)):
                trade = trades[j]
                if trade.buy_tick == timestamp:
                    trade.asset.price = trade.buy_price
                    new_trades.append(trade)
                    continue
                break

            i = j

            for pos in block.positions.copy():
                if pos.sell_tick == timestamp:
                    block.sell(pos)

            for pos in trade_requirement(new_trades, block):
                block.buy(pos)
                transaction_history.append(pos)

            hist.append(block.equity)

    acc = DemoAccount(name=account, liquidity=block.cash, trade_condition=trade_condition)
    return TradingResult(timestamps=trading_result.timestamps, history={account: hist}, transaction_history={account: [transaction_history]}, assets=trading_result.assets, accounts=[acc], lookup_path=trading_result.lookup_path, load_assets=False)
