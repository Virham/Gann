from .strategy import Strategy
from datetime import datetime
from .position import Long
from .indicators import *
from .asset import Asset

class IndexFund(Strategy):
    def on_asset(self, asset: Asset) -> None:
        if not len(self.positions) and (asset.name == "OSEBX.OL" or asset.name == "SPY" or asset.name == "NQ=F" or asset.name == "NDAQ"):
            self.buy(asset=asset, long=True, volume=self.buying_power / asset.price)


class BuyAndHold(Strategy):
    def __init__(self, asset : str = "", long=True):
        super().__init__()
        self.asset_to_buy = asset
        self.long = long


    def on_asset(self, asset):
        if asset not in self.positions:
            if not self.asset_to_buy or self.asset_to_buy == asset.name:
                self.buy(asset, long=self.long, volume=self.buying_power / asset.price)


class BuyAndSell(Strategy):
    def __init__(self, asset : str = ""):
        super().__init__()
        self.asset_to_buy = asset
    
    def on_asset(self, asset):
        if not self.asset_to_buy or self.asset_to_buy == asset.name:
            self.sell_all_asset(asset)
            self.buy(asset, long=True, cash=self.buying_power)
