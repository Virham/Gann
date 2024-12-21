from .position import Position


class TradeCondition:
    def __init__(self, commission=0, leverage=1, round_trip=False, percentage=True, minimum_commission=0):
        self.round_trip = round_trip
        self.percentage = percentage
        self.minimum_commission = minimum_commission

        self.commission = commission
        self.leverage = leverage

    def calculate_commission(self, position : Position, is_selling: bool):
        if is_selling and not self.round_trip:
            return 0

        if not self.percentage:
            return max(self.minimum_commission, self.commission * position.volume)

        price = position.sell_price if is_selling else position.buy_price
        return max(self.minimum_commission, price * position.volume * self.commission)

class PlatformConditions:
    IBKR = TradeCondition(commission=0.0035, round_trip=True, percentage=False, minimum_commission=0.35)
