from alpaca.trading.requests import MarketOrderRequest, StopLossRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.client import TradingClient
from alpaca.common.exceptions import APIError
from .position import Short, Long, Position
from typing import List, Dict, MutableSet
from .asset import Asset
import requests


class Account:
	def __init__(self, liquidity : float, leverage : float = 1, commission : float = 0, name : str = None):
		self.initial_liquidity = liquidity
		self.liquidity = liquidity
		self.leverage = leverage
		self.name = f"{self.__class__.__name__}{str(id(self))[-10:]}" if name is None else name

		self.positions : List[Dict[Asset, List[Position]]] = []
		self.transaction_history : List[List[Position]] = []
		self.equity_history : List[float] = []

		self.commission : float = commission # percentage
		self.money_manager = None

	def on_tick(self):
		self.equity_history.append(self.equity)
		self.money_manager.on_tick()

	@property
	def buying_power(self) -> float:
		buying_power = self.liquidity * self.leverage

		for strategy in self.positions:
			for positions in strategy.values():
				for position in positions:
					if isinstance(position, Long):
						buying_power += (position.buy_price * position.volume) * (self.leverage - 1)

					if isinstance(position, Short):
						buying_power -= (position.buy_price * position.volume) * (1 + self.leverage)

		return buying_power

	@property
	def equity(self) -> float:
		equity = self.liquidity

		for strategy in self.positions:
			for positions in strategy.values():
				for position in positions:
					equity += position.asset.price * (1 if isinstance(position, Long) else -1) * position.volume

		return equity

	def buy(self, position : Position):
		self.liquidity -= position.signed_size()

		return True

	def sell(self, position : Position):
		self.liquidity += (position.sell_price * position.volume) * (1 if isinstance(position, Long) else -1)
		self.liquidity -= position.size() * self.commission

		return True


class DemoAccount(Account):
	def __init__(self, name=None, liquidity=100_000, leverage=1, commission=0):
		super().__init__(liquidity, leverage, commission, name)


class AlpacaPlatform(Account):
	def __init__(self, trading_client : TradingClient) -> None:
		super().__init__(float(trading_client.get_account().last_equity))
		self.client : TradingClient = trading_client

	def on_tick(self):
		self.liquidity = float(self.client.get_account().last_equity)
		super().on_tick()

	def write_log(self, stock, message):
		with open("live_data/log.txt", "a") as f:
			datetime = stock.get(stock.index, "Datetime")
			a = f"{datetime} {stock.name}: {message} ${stock.price}\n"
			print(a)
			f.write(a)

	def buy(self, position : Position):
		super().buy(position)

		request = MarketOrderRequest(
			symbol=position.asset.name,
			qty=round(position.volume),
			side=OrderSide.BUY if position.is_long else OrderSide.SELL,
			time_in_force=TimeInForce.DAY
		)
		try:
			self.client.submit_order(order_data=request)
		except APIError as e:
			print(e)

		return True

	def sell(self, position : Position):
		super().sell(position)
		# position = self.client.get_open_position(position.asset.name)
		# trader.long_position[stock].price = float(position.avg_entry_price)
		try:
			self.client.close_position(position.asset.name)
		except APIError as e:
			print(e)

		return True
