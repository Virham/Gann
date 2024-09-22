from .asset import TradingObject, FakeAsset
import pandas_ta as ta
import pandas as pd
import numpy as np


class Indicator:
    def __init__(self, name : str, index : str = "Close", min_length=0):
        self.name = name
        self.index = index
        self.min_length = min_length

        self.cache = {}

    def get(self, asset, day=None):
        if day is None:
            day = asset.index

        try:
            return self.cache[asset][day]
        except KeyError:
            pass

        if day <= self.min_length:
            return np.nan

        indicator = self.calculate(asset)
        self.cache[asset] = np.array(indicator)

        return self.cache[asset][day]

    def calculate(self, asset):
        pass


class CustomIndicator:
    def __init__(self, name, caching : bool = True) -> None:
        self.name = name
        self.caching = caching
        self.cache = {}

    def get(self, asset, day=None):
        if day is None:
            day = asset.index

        try:
            self.cache[asset]
        except KeyError:
            self.cache[asset] = [np.nan] * asset.length

        if self.cache[asset][day] is not np.nan:
            return self.cache[asset][day]

        value = self.calculate(asset, day)
        self.update(value, asset, day)
        return value

    def calculate(self, asset, day):
        pass

    def update(self, value, asset, day):
        self.cache[asset][day] = value

class IndicatorChain:
    def __init__(self, indicators):
        self.indicators = indicators # asset -> first -> second ...
        self.cache = {}
        self.name = " ".join([indicator.name for indicator in self.indicators])

    def get(self, asset, index=None):
        if index is None:
            index = asset.index

        try:
            return self.cache[asset][index]
        except KeyError:
            pass

        current_asset = asset
        for indicator in self.indicators:
            if isinstance(indicator, CustomIndicator):
                data = [indicator.get(current_asset, i) for i in range(current_asset.length)]
            else:
                indicator.get(current_asset, current_asset.length - 1)
                data = indicator.cache[current_asset]
            
            current_asset = FakeAsset(data=pd.DataFrame({"Close": data}), name=indicator.name)
        
        self.cache[asset] = np.array(current_asset.data["Close"])

        return self.cache[asset][index]


class EMA(Indicator):
    def __init__(self, n : int, index : str = "Close"):
        super().__init__(f"EMA_{n}", index, min_length=n)
        self.n = n

    def calculate(self, asset):
        return ta.ema(asset.data[self.index], length=self.n)


class MA(CustomIndicator):
    def __init__(self, n, caching=True, index="Close") -> None:
          super().__init__(f"MA{n}", caching)
          self.n = n
          self.index = index
    
    def calculate(self, asset, day):
        if day == 0:
            return asset.data.iloc[0][self.index]
        start = max(0, day - self.n)
        end = max(1, day)
        span = asset.data.iloc[start:end][self.index]
        average = sum(span) / max(1, day - start)

        return average

class SMMA(CustomIndicator):
    def __init__(self, n, caching=True, index="Close") -> None:
        super().__init__(f"SMMA{n}", caching)
        self.n = n
        self.index = index
        self.MA = MA(n, caching=False, index=index)

    def calculate(self, asset, day):
        if day == 0:
            return asset.data.iloc[0][self.index]

        start = max(0, day - self.n)
        end = max(1, day)

        initial_sma = self.MA.get(asset, start)
        smma = initial_sma
        length = min(self.n, end - start)

        for i in range(1, length):
            price_i = asset.data.iloc[start + i][self.index]
            smma = (smma * (self.n - 1) + price_i) / self.n

        return smma


class CustomRSI(CustomIndicator):
    def __init__(self, n, caching=True, index="Close") -> None:
        super().__init__(f"RSI{n}", caching)
        self.n = n
        self.index = index
        self.SMMA = SMMA(self.n, caching=False, index=index)

    # wikipedia
    def calculate(self, asset, day):
        if day == 0:
            return 50

        start = max(0, day - self.n)
        end = max(1, day)
        last_data = list(asset.close[start:end + 1])

        length = min(len(last_data) - 1, self.n)

        upturns = [0] * length
        downturns = [0] * length

        for i in range(length):
            now = last_data[i + 1]
            prev = last_data[i]
            upturns[i] = now - prev if now > prev else 0
            downturns[i] = prev - now if prev > now else 0

        # calculates the smooth moving average on data that is not a asset
        USMMA = self.SMMA.get(TradingObject(data=pd.DataFrame({self.index: upturns}), name="Upturns"), length - 1)
        DSMMA = self.SMMA.get(TradingObject(data=pd.DataFrame({self.index: downturns}), name="Downturns"), length - 1)

        if DSMMA == 0:
            return 100
        return 100 - (100 / (1 + USMMA / DSMMA))


class RSI(Indicator):
    def __init__(self, n : int, index : str = "Close"):
        super().__init__(f"RSI_{n}", index, n)
        self.n = n

    def calculate(self, asset):
        return ta.rsi(asset.data[self.index], length=self.n)
    

class BollingerBandsUp(Indicator):
    def __init__(self, n : int, std : float, index : str = "Close"):
        super().__init__(f"BBU_{n}_{std}", index, n)
        self.n = n
        self.std = std

    def calculate(self, asset):
        result_index = f"BBU_{self.n}_{self.std}" + ".0" * (self.std % 1 == 0)
        return ta.bbands(asset.data[self.index], length=self.n, std=self.std)[result_index]

class BollingerBandsDown(Indicator):
    def __init__(self, n : int, std : float, index : str = "Close"):
        super().__init__(f"BBD_{n}_{std}", index, n)
        self.n = n
        self.std = std

    def calculate(self, asset):
        result_index = f"BBL_{self.n}_{self.std}" + ".0" * (self.std % 1 == 0)
        return ta.bbands(asset.data[self.index], length=self.n, std=self.std)[result_index]
    
class Volatillity(CustomIndicator):
    def __init__(self, n, std, index: str = "Close"):
        super().__init__("Volatility")
        self.bu = BollingerBandsUp(n, std, index)
        self.bd = BollingerBandsDown(n, std, index)

    def calculate(self, asset, day):
        upper = self.bu.get(asset, day)
        down = self.bd.get(asset, day)
        percentage = (upper / asset.price - 1) + (1 - down / asset.price)
        return percentage * 100


class Line(CustomIndicator):
    def __init__(self, v):
        super().__init__(f"Line{v}", False)
        self.v = v


    def calculate(self, asset, day):
        return self.v
    

class ATR(Indicator):
    def __init__(self, n : int):
        super().__init__(f"ATR_{n}", "Close", n)
        self.n = n

    def calculate(self, asset):
        return ta.atr(asset.data["High"], asset.data["Low"], asset.data["Close"], self.n)


class ADX(Indicator):
    def __init__(self, n):
        super().__init__(f"ADX_{n}", "Close", n)
        self.n = n

    def calculate(self, asset):
        return ta.adx(asset.data["High"], asset.data["Low"], asset.data["Close"], self.n)[self.name]


class realMA(CustomIndicator):
    def __init__(self, n) -> None:
        super().__init__(f"realMA{n}")
        self.n = n
    
    def calculate(self, asset, day):
        if day < self.n:
            return np.nan

        d = asset.data[day-self.n+1:day+1]["Close"]
        return np.average(d)


class Momentum(Indicator):
    def __init__(self, n):
        super().__init__(f"Mom{n}", "Close", n)
        self.n = n
 
    def calculate(self, asset):
        return ta.mom(pd.Series(asset.close), self.n)


class OnAsset(Indicator):
    def __init__(self, asset):
        super().__init__(f"On_{asset.name}")
        self.asset = asset
    
    def calculate(self, asset):
        return self.asset.close + asset.data["Close"]


class LambdaIndicator(CustomIndicator):
    def __init__(self, function, name : str = "", caching : bool = True) -> None:
        if not name:
            name = hex(id(function))[2:]

        super().__init__(f"Lambda_{name}", caching)
        self.function = function

    def calculate(self, asset, day):
        v = self.function(asset.close[day], day)
        return v
