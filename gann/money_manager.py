from .position import Position
from .strategy import Strategy
from .account import Account
from typing import List
from enum import Enum


class BalanceType(Enum):
    NONE = 0
    PERCENTAGE = 1
    PERFORMANCE = 2


class Block:
    def __init__(self, percentage : float, account : Account):
        self.strategies = []
        self.percentage = percentage / 100
        self.initial_percentage = self.percentage
        self.account = account
        self.cash = self.account.buying_power * self.percentage
        self.leverage = self.account.leverage
        self.positions = []

        self.last_cash = self.cash

    def add_strategy(self, strategy : Strategy):
        self.strategies.append(strategy)
        strategy.block = self

    @property
    def buying_power(self) -> float:
        buying_power = self.cash * self.leverage

        for position in self.positions:
            if position.is_long:
                buying_power += (position.buy_price * position.volume) * (self.leverage - 1)

            else:
                buying_power -= (position.buy_price * position.volume) * (1 + self.leverage)

        return buying_power

    @property
    def equity(self) -> float:
        equity = self.cash

        for position in self.positions:
            equity += position.asset.price * (1 if position.is_long else -1) * position.volume

        return equity


    def buy(self, position : Position):
        self.cash -= position.signed_size()
        self.positions.append(position)

    def sell(self, position : Position):
        self.cash += (position.sell_price * position.volume) * (1 if position.is_long else -1)
        self.cash -= position.size() * self.account.commission
        self.positions.remove(position)

    def get_position_values(self) -> float:
        value = 0
        for pos in self.positions:
            value += pos.signed_size()
        
        return value


class MoneyManager:
    def __init__(self, account : Account, balance_type : BalanceType=BalanceType.NONE, recalibrate_interval=1, performance_weight=0):
        self.blocks: List[Block] = []
        self.account = account
        self.account.money_manager = self
        self.balance_type = balance_type
        self.performance_weight = performance_weight
        self.percentage_used = 0
        self.recalibrate_interval = recalibrate_interval

        self.rest : Block = Block(0, self.account)
        self.tick = 0

    def on_tick(self):
        if self.balance_type == BalanceType.NONE:
            return
        
        self.tick += 1

        if self.tick % self.recalibrate_interval != 0:
            return

        if self.balance_type == BalanceType.PERCENTAGE:
            self._rebalance()
        elif self.balance_type == BalanceType.PERFORMANCE:
            self._performance()

    def _rebalance(self):
        total = self.account.buying_power

        for block in self.blocks:
            block.cash = self.account.buying_power * block.percentage - block.get_position_values()

    def _performance(self):
        total = self.account.buying_power
        performances = []

        for block in self.blocks:
            p = self._calculate_performance(block)
            performances.append(p if p else 0.001)

        if sum(performances) == 0:
            return

        performances = [p / sum(performances) for p in performances]

        for i, block in enumerate(self.blocks):
            p = performances[i]
            performances[i] = block.initial_percentage * (1 - self.performance_weight) + p * self.performance_weight

        for i, block in enumerate(self.blocks):
            block.percentage = performances[i]
            block.cash = self.account.buying_power * block.percentage - block.get_position_values()

    def _calculate_performance(self, block : Block) -> float:
        if len(block.strategies) == 0 or block.percentage == 0:
            return 0

        performance = 0

        for strategy in block.strategies:
            performance += strategy.history[-1] / strategy.history[-self.recalibrate_interval] - 1

        if performance < 0:
            return 0

        return performance / len(block.strategies) / block.percentage

    def allocate(self, percentage) -> Block:
        block = Block(percentage=percentage, account=self.account)
        self.blocks.append(block)
        self.percentage_used += percentage
        return block

    def _initialize(self):
        rest = self.account.buying_power
        for block in self.blocks:
            rest -= block.cash

        if rest < 0:
            raise OverflowError("Too much allocated!")

        self.rest.cash = rest
        self.rest.percentage = 1 - self.percentage_used / 100
        self.rest.initial_percentage = self.rest.percentage
        self.rest.last_cash = rest
        self.blocks.append(self.rest)