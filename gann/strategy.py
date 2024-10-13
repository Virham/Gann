from .position import Long, Short, Position
from .asset import Asset, OrderFlowAsset
from typing import Any, List, Dict
from datetime import datetime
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
        self.block = None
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
    def local_equity(self) -> float:
        equity = self.local_liquidity + self.initial_liquidity

        for positions in self.positions.values():
            for position in positions:
                equity += position.asset.price * (1 if isinstance(position, Long) else -1) * position.volume

        return equity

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
        if volume <= 0:
            return False

        if isinstance(asset, OrderFlowAsset):
            pos = self._buy_orderflow_asset(asset, long, volume, lower_target, upper_target, allow_partial_fill, cash)
        else:
            if cash:
                volume = cash / asset.price
            pos = self._buy_asset(asset, long, volume, lower_target, upper_target, price, allow_partial_fill)

        if not pos:
            return pos

        if asset not in self.positions:
            self.positions[asset] = []

        self.positions[asset].append(pos)
        self.transaction_history.append(pos)
        self.account.buy(pos)
        self.block.buy(pos)

        self.local_liquidity -= pos.signed_size()

        if lower_target or upper_target:
            self.limited_positions.append(pos)

        return pos

    def _buy_orderflow_asset(self, asset : OrderFlowAsset, long : bool, volume=1, lower_target=1, upper_target=0, allow_partial_fill=True, cash=0) -> Position:
        if not cash:
            price, new_volume = asset.get_buy_price(volume)
        else:
            price, new_volume = asset.get_buy_price(cash, is_cash=True)

        if not allow_partial_fill:
            if volume != new_volume:
                return

        volume = new_volume

        if self.buying_power < price * volume:
            if not allow_partial_fill:
                return
            
            volume = math.floor(self.buying_power / price)


        direction = Long if long else Short
        pos = direction(asset, price, volume, asset.index, self.tick, lower_target, upper_target)

        return pos

    def _buy_asset(self, asset : Asset, long : bool, volume=1, lower_target=0, upper_target=0, price=0, allow_partial_fill=True) -> Position:
        if price == 0:
            price = asset.price

        if self.buying_power < volume * price:
            if not allow_partial_fill:
                return

            volume = math.floor(self.buying_power / price)

        direction = Long if long else Short

        pos = direction(asset, price, volume, asset.index, self.tick, lower_target, upper_target)
        
        return pos

    def sell(self, position : Position):
        self.positions[position.asset].remove(position)
        position.sell_index = position.asset.index
        position.sell_tick = self.tick
        
        if isinstance(position.asset, OrderFlowAsset):
            sell_price = self._sell_orderflow_asset(position)
        else:
            sell_price = self._sell_asset(position)

        position.sell_price = sell_price

        self.account.sell(position)
        self.block.sell(position)
        self.local_liquidity += (position.sell_price * position.volume) * (1 if isinstance(position, Long) else -1)
        self.local_liquidity -= position.size() * self.account.commission

        if len(self.positions[position.asset]) == 0:
            del self.positions[position.asset]
        
        if position.lower_target or position.upper_target:
            self.limited_positions.remove(position)

    def _sell_asset(self, position : Position):
        return position.asset.price

    def _sell_orderflow_asset(self, position : Position):
        return position.asset.get_sell_price(position.volume)[0]

    def on_asset(self, asset : Asset) -> None:
        pass

    def _on_tick(self):
        self.history.append(self.local_equity)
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

    def sell_all_asset(self, asset):
        if asset not in self.positions:
            return

        for position in self.positions[asset]:
            self.sell(position)
