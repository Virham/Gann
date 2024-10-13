from alpaca.trading.requests import MarketOrderRequest, StopLossRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.client import TradingClient
from alpaca.common.exceptions import APIError
from .position import Short, Long, Position
from typing import List, Dict, MutableSet
from .asset import Asset
import requests
from .cash_block import CashBlock
from .trade_condition import TradeCondition


class Account:
	def __init__(self, liquidity : float, trade_condition: TradeCondition, name : str = None):
		self.name = f"{self.__class__.__name__}{str(id(self))[-10:]}" if name is None else name

		self.initial_liquidity = liquidity
		self.liquidity = liquidity


		self.positions : List[Dict[Asset, List[Position]]] = []
		self.transaction_history : List[List[Position]] = []
		self.equity_history : List[float] = []

		self.trade_condition = trade_condition
		self.blocks: List[CashBlock] = []

		self.block_percentages: List[float] = []
		self.rest_block: CashBlock = None

	def on_tick(self):
		self.equity_history.append(self.equity)

	def _create_rest(self) -> CashBlock:
		rest_percentage = 100 - sum(self.block_percentages)
		self.rest_block = self.allocate(rest_percentage)
		return self.rest_block


	def allocate(self, percentage: float) -> CashBlock:
		if percentage + sum(self.block_percentages) > 100:
			raise OverflowError("Allocation surpassing 100%!")

		self.block_percentages.append(percentage)
		block = CashBlock(self.initial_liquidity * percentage / 100, self.trade_condition)
		self.blocks.append(block)

		return block

	@property
	def buying_power(self) -> float:
		buying_power = 0

		for block in self.blocks:
			buying_power += block.buying_power
		
		return buying_power

	@property
	def equity(self) -> float:
		equity = 0

		for block in self.blocks:
			equity += block.equity
			# print(equity)

		return equity

	def buy(self, position : Position):
		self.liquidity -= position.signed_size()
		self.liquidity -= self.trade_condition.calculate_commission(position, is_selling=False)

		return True

	def sell(self, position : Position):
		self.liquidity += (position.sell_price * position.volume) * position.side
		self.liquidity -= self.trade_condition.calculate_commission(position, is_selling=True)

		return True


class DemoAccount(Account):
	def __init__(self, name=None, liquidity=100_000, trade_condition: TradeCondition=TradeCondition()):
		super().__init__(liquidity, trade_condition, name)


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
