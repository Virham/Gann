from .asset import Asset

class Position:
    is_long = None
    def __init__(self, asset, price, volume, index, tick, lower_target=0, upper_target=0):
        self.asset : Asset = asset
        self.volume = volume

        # acts as stop loss and target but side indifferent
        self.lower_target = lower_target
        self.upper_target = upper_target

        self.buy_price = price
        self.buy_index = index

        self.sell_price = 0
        self.sell_index = -1

        self.buy_tick = tick
        self.sell_tick = -1

        self.data = {}

    def reached_limits(self):
        if self.upper_target:
            if self.asset.price >= self.upper_target:
                return True
        
        if self.lower_target:
            if self.asset.price <= self.lower_target:
                return True
        
        return False

    def get_returns(self) -> float:
        pass

    def size(self) -> float:
        return self.buy_price * self.volume
    
    def signed_size(self) -> float:
        return self.size() * (1 if self.is_long else -1)

    @property
    def profit(self) -> float:
        return 0
    
    @property
    def profit_pct(self) -> float:
        pass
    
    @property
    def side(self):
        return 1 if self.is_long else -1


class Long(Position):
    is_long = True

    def get_returns(self):
        return self.sell_price / self.buy_price

    @property
    def profit(self):
        return self.asset.price - self.buy_price

    @property
    def profit_pct(self) -> float:
        return self.asset.price / self.buy_price

class Short(Position):
    is_long = False

    def get_returns(self):
        return self.buy_price / self.sell_price

    @property
    def profit(self):
        return self.buy_price - self.asset.price

    @property
    def profit_pct(self) -> float:
        return self.buy_price / self.asset.price
