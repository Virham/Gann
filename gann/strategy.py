from .position import Long, Short, Position
from .asset import Asset, OrderFlowAsset
from typing import Any, List, Dict
from datetime import datetime
from .cash_block import CashBlock
from .account import Account
import random
import math


class OutOfMoney(Exception):
    pass


class Strategy:
    def __init__(self):
        self.account : Account = None
        self.positions : Dict[Asset, List[Position]] = {}

        self.history = []
        self.transaction_history = []
        self.limited_positions = []

        self.data_handler = None
        self.pipeline = None
        self.block: CashBlock = None
        self.local_liquidity = 0

        self.init()

    def init(self):
        pass

    def __call__(self, asset) -> Any:
        for pos in self.limited_positions:
            self.handle_limits(pos)

        self.on_asset(asset)

    @property
    def initial_liquidity(self) -> float:
        return self.account.initial_liquidity

    @property
    def buying_power(self) -> float:
        return self.block.buying_power

    @property
    def equity(self) -> float:
        return self.account.equity

    @property
    def name(self) -> str:
        return self.__class__.__name__

    @property
    def tick(self) -> int:
        return self.data_handler.tick

    @property
    def datetime(self) -> datetime:
        return self.data_handler.datetime

    @property
    def assets(self) -> Dict[str, Asset]:
        return {asset.name: asset for asset in self.data_handler.assets}

    @property    
    def flattened_positions(self) -> List[Asset]:
        postitions = []
        for pos in self.positions.values():
            postitions.extend(pos)

        return postitions

    def _has_sided_position(self, asset, side) -> bool:
        if not asset in self.positions:
            return False

        for pos in self.positions[asset]:
            if pos.is_long == side:
                return pos
        
        return False

    def has_long_position(self, asset) -> bool:
        return self._has_sided_position(asset, True)

    def has_short_position(self, asset) -> bool:
        return self._has_sided_position(asset, False)

    def buy(self, asset : Asset, long : bool, volume=1, cash=0, lower_target=0, upper_target=0, price=0, allow_partial_fill=True) -> bool:
        if price == 0:
            price = asset.price
 
        if cash:
            volume = cash / price

        if volume <= 0:
            return False


        direction = Long if long else Short
        pos = direction(asset, price, volume, asset.index, self.tick, lower_target, upper_target)
    
        if pos.signed_size() > self.buying_power:
            return

        commission = self.block.trade_condition.calculate_commission(pos, is_selling=False)

        if pos.signed_size() + commission > self.buying_power:
            if not allow_partial_fill:
                return
            
            volume -= commission / price

        if not self.block.buy(pos):
            return

        if asset not in self.positions:
            self.positions[asset] = []

        self.positions[asset].append(pos)
        self.transaction_history.append(pos)
        self.account.buy(pos)

        if lower_target or upper_target:
            self.limited_positions.append(pos)

        return pos

    def sell(self, position : Position):
        self.positions[position.asset].remove(position)

        position.sell_index = position.asset.index
        position.sell_tick = self.tick
        position.sell_price = position.asset.price

        self.account.sell(position)
        self.block.sell(position)

        if len(self.positions[position.asset]) == 0:
            del self.positions[position.asset]

        if position.lower_target or position.upper_target:
            self.limited_positions.remove(position)

    def on_asset(self, asset : Asset) -> None:
        pass

    def _on_tick(self):
        self.on_tick()

    def on_tick(self) -> None:
        pass

    def on_start(self) -> None:
        pass

    def on_end(self) -> None:
        pass

    def handle_limits(self, position : Position) -> None:
        if position.reached_limits():
            self.sell(position)
            return True
        return False

    def __hash__(self) -> int:
        return hash(str(self))

    def sell_all(self):
        for asset in list(self.positions.keys()):
            for position in self.positions[asset].copy():
                self.sell(position=position)

    def sell_asset(self, asset):
        if asset not in self.positions:
            return

        for position in self.positions[asset]:
            self.sell(position)
