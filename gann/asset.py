from .trading_object import TradingObject
from .parsing import get_name
from datetime import datetime
import pandas as pd
import numpy as np


class Asset(TradingObject):
    def __init__(self, path="", dataframe=None, name=None, spread=0, spread_range=0):
        super().__init__(path, dataframe, name)
        self.setup()
        self.price = self.close[0] if len(self.close) else 0

        self.spread = spread
        self.spread_range = spread_range

        if "Datetime" in self.data.columns:
            self.datetime = self.data["Datetime"].to_list()
            self.start = self.datetime[0]
            self.end = self.datetime[-1]

    def setup(self):
        self.close = self._get("Close")
        self.open = self._get("Open")
        self.low = self._get("Low")
        self.high = self._get("High")
        self.volume = self._get("Volume")

    def add(self, data):
        self.data = pd.concat([self.data, pd.DataFrame([data])])
        self.data.drop_duplicates(subset="Datetime", inplace=True)
        self.data.sort_values(inplace=True, by="Datetime")
        self.data.reset_index(inplace=True, drop=True) 

        self.setup()

    @property
    def timeframe(self):
        return self.path.split(" ")[1]

    def candle_height(self, i):
        return self.data["Close"][i] - self.data["Open"][i]

    def date_index(self, date) -> int:
        if not isinstance(date, str):
            date = date.strftime("%Y-%m-%d %H:%M")

        try:
            return self.datetime.index(pd.Timestamp(date))
        except ValueError:
            return -1

    def aggregate(self, minutes):
        columns = self.data.columns
        aggs = {
            "Open": "first",
            "Close": "last",
            "High": "max",
            "Low": "min",
            "Volume": "sum"
        }
        aggs = {i: v for i, v in aggs.items() if i in columns}

        df = self.data
        df.set_index("Datetime", inplace=True)
        df = df.resample(f"{minutes}min").agg(aggs)
        df.dropna(inplace=True)
        df.reset_index(inplace=True)
        self.data = df
        self.setup()

        return self

    def load(self):
        self.price = self.close[self.index]


# for calculating indicators on arbitrary data
class FakeAsset(Asset):
    def __init__(self, data, name=""):
        if isinstance(data, dict):
            dataframe = pd.DataFrame(data)
        elif isinstance(data, pd.DataFrame):
            dataframe = data
        else:
            dataframe = pd.DataFrame({"Close": data})

        super().__init__(
            dataframe=dataframe,
            name=name if name else "FakeAsset%d" % id(self)
        )


class OrderFlowAsset(TradingObject):
    def __init__(self, path):
        super().__init__(path)
        self.spread = self._get("Spread")
        self.ask = self._get_orderflow("ask")
        self.bid = self._get_orderflow("bid")

        self.datetime = list(self.data["Datetime"])

        self.price = 0

    def _get_orderflow(self, collumn):
        ask = []

        for i in range(self.length):
            ask.append([])
            for j in range(1, 6):
                ask[-1].append((self.data[f"{collumn}{j}"][i], self.data[f"{collumn}_volume{j}"][i]))

        return ask

    def _get_price_volume(self, volume, column):
        orderflow = column[self.index]
        orders = []

        for i in orderflow:
            new_volume = min(volume, i[1])
            volume -= new_volume
            orders.append((i[0], new_volume))
            if not volume:
                break

        total_volume = sum([i[1] for i in orders])
        total_cost = sum([i[0] * i[1] for i in orders])
        return (total_cost / total_volume, total_volume)

    def _get_price_cash(self, cash, column):
        orderflow = column[self.index]
        orders = []

        for i in orderflow:
            new_volume = min(cash / i[0], i[1])
            volume -= new_volume
            orders.append((i[0], new_volume))
            if not cash:
                break

        total_volume = sum([i[1] for i in orders])
        total_cost = sum([i[0] * i[1] for i in orders])
        return (total_cost / total_volume, total_volume)

    def get_buy_price(self, value, is_cash=False):
        '''
        value: cash if is_cash else volume
        '''
        if not is_cash:
            return self._get_price(volume, self.ask)
        return

    def get_sell_price(self, value, is_cash=False):
        '''
        value: cash if is_cash else volume
        '''
        if not is_cash:
            return self._get_price(volume, self.bid)

    def get_spread(self, value, is_cash=False):
        '''
        value: cash if is_cash else volume
        Given in percentage.
        '''
        if is_cash:
            return (self.get_buy_price(volume)[0] / self.get_sell_price(volume)[0] - 1) * 100

    def load(self):
        self.price = self.ask[self.index][0][0]


class UnloadedAsset:
    def __init__(self, path):
        self.path = path
        self.price = 0
        self.name = get_name(path)
    
    def load(self) -> Asset:
        return Asset(self.path)
