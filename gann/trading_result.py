from .trade_condition import TradeCondition, Commission, CommissionType
from .position import Position, Long, Short
from datetime import datetime
from typing import Dict, List
from .asset import Asset, UnloadedAsset
from .parsing import get_name
import numpy as np
import base64
import pickle
import json
import time


class TradingResult:
	def __init__(
		self,
		path : str = None,
		timestamps : List[datetime] = None,
		history : Dict[str, List[float]] = None,
		transaction_history : Dict[str, List[List[Position]]] = None,
		assets : List[Asset] = None,
		accounts : List = None,
		lookup_path : str = None,
		load_assets : bool = True):

		if path is not None:
			start = time.time()
			assets, lookup_path, timestamps, history, transaction_history, trade_conditions = self._load_from_file(path, load_assets)
			print("** Loading time: %.2f" % (time.time() - start))

		self.assets = {asset.name: asset for asset in assets}

		self.lookup_path = lookup_path
		self.timestamps : List[datetime] = timestamps
		self.history = history
		self.transaction_history = transaction_history
		self.trade_conditions = self._get_trade_conditions(accounts) if accounts else trade_conditions

	def save(self, log_file):
		with open(f"{log_file}.json", "w", encoding="utf-8") as f:
			json.dump(self.to_log(), f)

	def _get_trade_conditions(self, accounts):
		conditions = {}

		for account in accounts:
			conditions[account.name] = account.trade_condition

		return conditions

	def _load_from_file(self, path, load_assets : bool):
		with open(path, "r") as f:
			data = json.load(f)

		assets = data["assets"]
		if load_assets:
			if load_assets == True:
				assets = [Asset(p) for p in assets]
			else:
				assets = [Asset(p) if get_name(p) in load_assets else UnloadedAsset(p) for p in assets]
		else:
			assets = [UnloadedAsset(p) for p in assets]

		lookup_path = data["lookup_path"]

		decoded = base64.b64decode(data["timestamps"])
		timestamps = pickle.loads(decoded)

		history = data["history"]
		transaction_history = self.convert_transaction_history(data["transaction_history"], assets)


		trade_conditions = {}

		if "trade_conditions" in data:
			for acc, condition in data["trade_conditions"].items():
				trade_conditions[acc] = TradeCondition(
					commission=Commission(condition["commission"], CommissionType[condition["commission_type"]]),
					min_commission=Commission(condition["min_commission"], CommissionType[condition["min_commission_type"]]),
					max_commission=Commission(condition["max_commission"], CommissionType[condition["max_commission_type"]]),
					leverage=condition["leverage"],
					round_trip=condition["round_trip"])
		else:
			print("!! TradingResult does not include trading conditions.")


		return assets, lookup_path, timestamps, history, transaction_history, trade_conditions

	def get_accounts(self) -> List[str]:
		return list(self.history.keys())

	def get_transaction_history(self, account : str) -> List[Position]:
		hist = []

		for h in self.transaction_history[account]:
			hist.extend(h)

		return hist

	def to_position(self, pos, assets):
		buy_price = pos[0]
		buy_index = pos[1]
		buy_tick = pos[2]
		sell_price = pos[3]
		sell_index = pos[4]
		sell_tick = pos[5]
		volume = pos[6]
		lower_target = pos[7]
		upper_target = pos[8]
		is_long = pos[9]
		asset = assets[pos[10]]

		Pos = Long if is_long else Short
		position = Pos(asset, buy_price, volume, buy_index, buy_tick, lower_target, upper_target)
		position.sell_price = sell_price
		position.sell_index = sell_index
		position.sell_tick = sell_tick

		if len(pos) == 12:
			position.data = pos[11]

		return position

	def convert_transaction_history(self, transaction_history, assets):
		hist = {}

		for account in transaction_history.keys():
			hist[account] = []
			for positions in transaction_history[account]:
				real_positions = [self.to_position(p, assets) for p in positions]
				hist[account].append(real_positions)

		return hist

	def log_transaction_history(self, positions : List[Position], asset_index):
		json_history = []

		for pos in positions:
			data = [
				pos.buy_price,
				pos.buy_index,
				pos.buy_tick,
				pos.sell_price,
				pos.sell_index,
				pos.sell_tick,
				pos.volume,
				pos.lower_target,
				pos.upper_target,
				pos.is_long,
				asset_index[pos.asset.name]
			]
			if pos.data:
				data.append(pos.data)

			json_history.append(data)

		return json_history
		
	def to_log(self):

		sorted_assets = sorted(self.assets.values(), key=lambda asset: asset.name)
		asset_index = {asset.name: i for i, asset in enumerate(sorted_assets)}

		assets = [asset.path for asset in sorted_assets]

		serialized = pickle.dumps(self.timestamps)
		encoded = base64.b64encode(serialized)
		timestamps = encoded.decode(encoding="utf-8")

		transaction_history = {}
		trade_conditions = {}

		for account in self.get_accounts():
			condition = self.trade_conditions[account]
			trade_conditions[account] = {
				"commission": condition.commission.commission,
				"commission_type": condition.commission.commission_type.name,
				"min_commission": condition.minimum_commission.commission,
				"min_commission_type": condition.minimum_commission.commission_type.name,
				"max_commission": condition.maximum_commission.commission,
				"max_commission_type": condition.maximum_commission.commission_type.name,
				"leverage": condition.leverage,
				"round_trip": condition.round_trip,
			}

			transaction_history[account] = [self.log_transaction_history(positions, asset_index) for positions in self.transaction_history[account]] # jsonifying every position for every strategy

		return {
			"trade_conditions": trade_conditions,
			"assets": assets,
			"lookup_path": self.lookup_path,
			"timestamps": timestamps,
			"history": self.history,
			"transaction_history": transaction_history
		}

	def add_average(self, trader1 : str, trader2 : str, new_name : str):
		self.history[new_name] = list((np.array(self.history[trader1]) + np.array(self.history[trader2])) / 2)
		self.transaction_history[new_name] = self.transaction_history[trader1] + self.transaction_history[trader2]