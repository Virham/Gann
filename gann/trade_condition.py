from .position import Position
from enum import Enum
import math


class CommissionType(Enum):
    PERCENTAGE = 1
    SHARES = 2
    CASH = 3


class Commission:
    def __init__(self, commission=0, commission_type: CommissionType=CommissionType.PERCENTAGE):
        self.commission = commission
        self.commission_type = commission_type

    def get_commission(self, shares: float, price: float):
        if self.commission_type == CommissionType.CASH:
            return self.commission

        if self.commission_type == CommissionType.PERCENTAGE:
            return shares * price * self.commission

        return shares * self.commission


class TradeCondition:
    def __init__(self, commission: Commission=None, min_commission: Commission=None, max_commission: Commission=None, leverage=1, round_trip=False):
        self.commission = commission if commission else Commission()
        self.minimum_commission = min_commission if commission else Commission()
        self.maximum_commission = max_commission if commission else Commission()

        self.round_trip = round_trip
        self.leverage = leverage

    def calculate_commission(self, position : Position, is_selling: bool):
        if is_selling and not self.round_trip:
            return 0

        price = position.sell_price if is_selling else position.buy_price
        c = self.commission.get_commission(position.volume, price) if self.commission else 0
        mi = self.minimum_commission.get_commission(position.volume, price) if self.minimum_commission else 0
        ma = self.maximum_commission.get_commission(position.volume, price) if self.maximum_commission else math.inf

        return min(max(c, mi), ma)


class PlatformConditions:
    IBKR = TradeCondition(
        commission=Commission(0.0035, CommissionType.SHARES),
        min_commission=Commission(0.35, CommissionType.CASH),
        max_commission=Commission(0.01),
        round_trip=True)
