from .position import Position
from typing import List
from .asset import Asset
from enum import Enum
from .trade_condition import TradeCondition


class CashBlock:
    def __init__(self, cash: float, trade_condition: TradeCondition):
        self.trade_condition = trade_condition
        self.cash = cash
        self.initial_cash = cash

        self.positions = []

    @property
    def buying_power(self) -> float:
        buying_power = self.cash * self.trade_condition.leverage

        for position in self.positions:
            if position.is_long:
                buying_power += (position.buy_price * position.volume) * (self.trade_condition.leverage - 1)

            else:
                buying_power -= (position.buy_price * position.volume) * (1 + self.trade_condition.leverage)

        return buying_power

    @property
    def equity(self) -> float:
        equity = self.cash

        for position in self.positions:
            equity += position.asset.price * position.side * position.volume

        return equity

    def buy(self, position : Position):
        size = position.signed_size()
        commission = self.trade_condition.calculate_commission(position, is_selling=False)
        total_loss = size + commission

        if self.buying_power < size:
            return False

        if self.buying_power < total_loss:
            position.volume -= commission / position.buy_price

        self.cash -= total_loss
        self.positions.append(position)

        return True


    def sell(self, position : Position):
        self.cash += (position.sell_price * position.volume) * position.side
        self.cash -= self.trade_condition.calculate_commission(position, is_selling=True)

        self.positions.remove(position)

    def get_position_values(self) -> float:
        value = 0
        for pos in self.positions:
            value += pos.signed_size()

        return value
