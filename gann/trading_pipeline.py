from .data_requirement import DataRequirement, RealtimeData, HistoricalData, TickData, Realtime, Historical
from .data_handler import RealtimeDataHandler, HistoricalDataHandler
from rich.progress import Progress, TimeElapsedColumn
from .strategy import Strategy, OutOfMoney
from typing import MutableSet, List, Dict
from .trading_result import TradingResult
from .money_manager import MoneyManager
from .position import Position, Long
from .account import DemoAccount
from .account import Account
from .utilities import HOST
import numpy as np
import datetime
import requests
import dotenv
import copy
import json
import time
import math
import sys
import os


class TradingPipeline:
	def __init__(self, name="Pipeline", should_save=False, sell_everything=True, use_min_range=False, store_trades=True, should_graph_realtime=False):
		self.name = name
		self.data_handler = None

		self.strategies : List[Strategy] = []
		self.callback_once = []
		self.asset_callback = []
		self.tick_callback = []
		self.requirements: List[DataRequirement] = []
		self.accounts : MutableSet[Account] = set()

		self.tick_data_callback = []

		self.should_save = should_save
		self.sell_everything = sell_everything
		self.use_min_range = use_min_range
		self.store_trades = store_trades
		self.should_graph_realtime = should_graph_realtime
		self.realtime = None # initialized in requirements_mixed

		self.log_file = self.setup_logging()
		self.timestamps = []
		self.data = {}

	def setup_logging(self):
		current_date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

		if self.should_save:
			if not os.path.exists("logs"):
				os.mkdir("logs")

		name = f"logs/{self.name}%s.json"

		if not os.path.exists(name % ""):
			return name % ""
		
		i = 1
		while True:
			if not os.path.exists(name % i):
				return name % i

			i += 1

	def add(self, strategy : Strategy, data_requirement : DataRequirement, account : Account) -> Strategy:
		self.asset_callback.append(strategy)
		self.strategies.append(strategy)
		self.requirements.append(data_requirement)
		self.tick_callback.append(strategy._on_tick)

		self.accounts.add(account)

		account.positions.append(strategy.positions)
		account.transaction_history.append(strategy.transaction_history)
		strategy.account = account
		strategy.pipeline = self

		return strategy

	def add_callback(self, callback, data_requirement):
		self.requirements.append(data_requirement)
		self.asset_callback.append(lambda asset: callback(asset, self))

	def add_callback_once(self, callback, data_requirement):
		self.callback_once.append((callback, data_requirement))

	def add_tick_callback(self, callback):
		self.tick_callback.append(lambda: callback(self))

	def add_timed_callback(self, callback, tick_data : TickData):
		self.tick_data_callback.append((tick_data, callback))

	def make_result(self) -> TradingResult:
		history = {account.name: account.equity_history for account in self.accounts}
		transaction_history = {account.name: account.transaction_history for account in self.accounts}
		result = TradingResult(timestamps=self.timestamps, history=history, transaction_history=transaction_history, assets=self.data_handler.assets, accounts=list(self.accounts))
		if not self.realtime:
			result.lookup_path = self.data_handler.generate_lookup_path()

		return result

	def requirements_mixed(self) -> bool:
		for req in self.requirements:
			if self.realtime is None:
				self.realtime = isinstance(req, Realtime)
				continue

			if isinstance(req, Realtime) != self.realtime:
				return True

		return False

	def backtesting_live_account(self):
		if self.realtime:
			return
		
		for account in self.accounts:
			if type(account) != DemoAccount:
				return True
		
		return False

	def setup(self):
		start = time.time()

		if self.requirements_mixed():
			raise TypeError("Realtime and Historical data handlers mixed")

		if self.backtesting_live_account():
			raise TypeError("Trying to backtest on a live account!")

		handler_class = RealtimeDataHandler if self.realtime else HistoricalDataHandler
		self.data_handler = handler_class(pipeline=self)

		for account in self.accounts:
			if account.money_manager is None:
				account.money_manager = MoneyManager(account)
			
		for strategy in self.strategies:
			strategy.data_handler = self.data_handler
			if strategy.block is None:
				strategy.block = strategy.account.money_manager.rest
				strategy.block.add_strategy(strategy)

		for account in self.accounts:
			account.money_manager._initialize()
		
		if self.realtime and self.store_trades:
			self.establish_connection()

		print("** Loading time: %.2fs" % (time.time() - start))

	def establish_connection(self):
		pass

	def prepare(self, base_file):
		data = {}

		with open(base_file, "r") as f:
			file = f.read()

		data["file"] = file
		data["accounts"] = [acc.name for acc in self.accounts]
		data["strategies"] = [str(type(strat)).split(".")[-1].removesuffix("'>") for strat in self.strategies]
		data["name"] = self.name

		return data

	def upload(self):
		if input("** Are you sure?") != "i am sure":
			print("** Exiting")
			return
		
		payload = self.prepare(sys.argv[0])
		
		response = requests.post(f"http://{HOST}:5000/pipeline", json=payload)
		print(response.text)

	def execute(self) -> TradingResult:
		if not self.data_handler:
			self.setup()

		try:
			for callback, req in self.callback_once:
				data = {asset.name: asset for asset in req.get()}
				callback(data, self)

			self.data_handler.run(self.timestamps)
		except OutOfMoney:
			pass

		if self.sell_everything:
			for strategy in self.strategies:
				strategy.sell_all()

		data = self.make_result()

		if self.should_save:
			with open(self.log_file, "w", encoding="utf-8") as f:
				json.dump(data.to_log(), f)

		return data
