from .account import Account


class TradeCondition:
    def __init__(self, account: Account=None, commission=0, leverage=1, round_trip=False, percentage=True, minimum_commission=0):
        self.round_trip = round_trip
        self.percentage = percentage
        self.minimum_commission = minimum_commission

        if account:
            self.commission = account.commission
            self.leverage = account.leverage
            return

        self.commission = commission
        self.leverage = leverage


