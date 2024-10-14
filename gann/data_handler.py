from .data_requirement import RealtimeData, HistoricalData, DataRequirement, TickData
from rich.progress import Progress, TimeElapsedColumn
from .strategy import Strategy, OutOfMoney
from .trading_result import TradingResult
import matplotlib.pyplot as plt
from datetime import datetime
from .utilities.files import HOST
from .asset import Asset
from typing import List
from io import StringIO
import pandas as pd
import websockets
import threading
import requests
import hashlib
import asyncio
import json
import os


class DataHandler:
	def __init__(self, pipeline):
		self.requirements: List[DataRequirement] = pipeline.requirements
		self.strategies: List[Strategy] = pipeline.strategies
		self.accounts = pipeline.accounts

		self.asset_callback = pipeline.asset_callback
		self.tick_callback = pipeline.tick_callback

		self.tick = -1
		self.datetime = None

	def run(self, timestamps) -> TradingResult:
		pass

	def new_tick(self, timestamps, timestamp):
		timestamps.append(timestamp)
		self.datetime = timestamp
		self.tick += 1

		for callback in self.tick_callback:
			callback()

		for account in self.accounts:
			account.on_tick()
			if account.equity_history[-1] <= 0:
				raise OutOfMoney()


class HistoricalDataHandler(DataHandler):
	def __init__(self, pipeline):
		super().__init__(pipeline)
		self.trading_cache = os.path.join(os.path.expanduser("~"), ".trading_cache")
		self.url = f"https://{HOST}:5000"

		self.use_min_range = pipeline.use_min_range

		self.assets = self.get_data()
		self.lookup = self.get_lookup()

	def get_strategy_lookup(self):
		lookup = {}

		for i, req in enumerate(self.requirements):
			for asset in req.get().values():
				if asset not in lookup:
					lookup[asset] = []
				lookup[asset].append(i)

		return lookup

	def get_data(self):
		if not os.path.exists(self.trading_cache):
			os.mkdir(f"{self.trading_cache}")

		assets = set()
		for req in self.requirements:
			requested = req.get().values()
			for asset in requested:
				assets.add(asset)

		return sorted(list(assets), key=lambda asset: asset.name)

	def generate_lookup_path(self) -> str:
		path_id = ""
		for req in self.requirements:
			for path in req.get_paths():
				path_id += path

			if req.fill_gaps:
				path_id += "fill_gaps"

			path_id += "|"

		if self.use_min_range:
			path_id += "min_range"

		hash_obj = hashlib.sha256()
		hash_obj.update(path_id.encode("utf-8"))
		name = hash_obj.hexdigest()
		return os.path.join(self.trading_cache, f"{name}.json")

	def get_lookup(self):
		p = self.generate_lookup_path()

		if os.path.exists(p):
			print("** Loading lookup table")
			with open(p, "r") as f:
				return json.load(f)

		lookup = self.generate_lookup_table()
		with open(p, "w") as f:
			json.dump(lookup, f)

		return lookup

	def generate_lookup_table(self):
		print("** Generating lookup table.")
		data = {}

		min_start = ""
		min_end = "It doesn't matter what the first message is as long as it's over numbers"

		for i, asset in enumerate(self.assets):
			min_start = max(min_start, str(asset.datetime[0]))
			min_end = min(min_end, str(asset.datetime[-1]))

			for j in range(asset.length):
				time = str(asset.datetime[j])
				if time not in data:
					data[time] = []

				data[time].append((i, j))

		sorted_keys = sorted(data.keys())
		if self.use_min_range:
			start_i = sorted_keys.index(min_start)
			end_i = sorted_keys.index(min_end)
			sorted_keys = sorted_keys[start_i:end_i]

		lookup = []

		strategy_lookup = self.get_strategy_lookup()

		for key in sorted_keys:
			for pair in data[key]:
				lookup.extend([0, *pair])

			for i, strategy in enumerate(self.asset_callback):
				if self.requirements[i].fill_gaps and self.date_contains_strategy(self.requirements[i], data[key]):
					for asset in self.requirements[i].loaded_assets:
						lookup.extend([1, i, self.assets.index(asset)])
					continue

				for pair in data[key]:
					if i in strategy_lookup[self.assets[pair[0]]]:
						lookup.extend([1, i, pair[0]])

		return lookup

	def date_contains_strategy(self, strat : DataRequirement, data) -> bool:
		for d in data:
			if self.assets[d[0]] in strat.loaded_assets:
				return True

		return False

	def run_lookup(self, timestamps, progress) -> TradingResult:
		task = progress.add_task("[green]Backtesting", total=len(self.lookup) // 3)
		in_strategy_stage = True

		for strategy in self.strategies:
			strategy.on_start()

		for i in range(0, len(self.lookup), 3):
			progress.update(task, advance=1)
			if not self.lookup[i]:
				asset = self.assets[self.lookup[i + 1]]
				asset.index = self.lookup[i + 2]
				asset.load()

				if in_strategy_stage:
					in_strategy_stage = False
					self.new_tick(timestamps, asset.datetime[asset.index])

				continue

			in_strategy_stage = True
			self.asset_callback[self.lookup[i + 1]](self.assets[self.lookup[i + 2]])

		for strategy in self.strategies:
			strategy.on_end()


	def run(self, timestamps, progress=None) -> TradingResult:
		if progress:
			return self.run_lookup(timestamps, progress)

		with Progress(*Progress.get_default_columns(), TimeElapsedColumn()) as progress:
			return self.run_lookup(timestamps, progress)


class RealtimeDataHandler(DataHandler):
	def __init__(self, pipeline):
		super().__init__(pipeline)
		self.pipeline = pipeline
		self.url = f"ws://{HOST}:3000"
		self.api = f"http://{HOST}:5000"

		self.lookup = self.generate_lookup_table()
		self.assets = self.download_starting_data()


	def generate_lookup_table(self):
		lookup = {}

		for i, req in enumerate(self.requirements):
			for symbol in req.symbols:
				if symbol not in lookup:
					lookup[symbol] = []
				lookup[symbol].append(self.asset_callback[i])

		return lookup

	def download_starting_data(self):
		assets = {}

		for symbol in self.lookup.keys():
			assets[symbol] = self.download_asset(symbol, self.calculate_datapoints(symbol))

		return assets

	def calculate_datapoints(self, symbol):
		datapoints = 0

		for req in self.requirements:
			if isinstance(req, RealtimeData):
				if symbol in req.symbols:
					datapoints = max(datapoints, req.initial_datapoints)

		return datapoints

	def download_asset(self, symbol, datapoints):
		response = requests.get("%s/latest" % self.api, params={
			"asset": symbol,
			"datapoints": datapoints,
			"timeframe": "1m"
		})

		return Asset(name=symbol, dataframe=pd.read_json(StringIO(response.text)))

	async def send_data_requests(self, websocket):
		for asset in self.assets.keys():
			await websocket.send(json.dumps({"asset": asset}))

	def append_data(self, data):
		asset = self.assets[data["asset"]]
		data["Datetime"] = datetime.strptime(data["Datetime"], "%Y-%m-%d %H:%M")
		asset.add({k: v for k,v in data.items() if k in ["Datetime", "Close", "Open", "Low", "High", "Volume"]})
		asset.index = asset.length - 1
		asset.price = asset.close[asset.index]

	async def handle_tick_data(self, timer):
		async for tick in timer[0].wait():
			timer[1](tick, self.pipeline)

	async def real_time_plot(self):
		# Enable interactive mode in Matplotlib
		plt.ion()

		# Create the initial plot
		fig, ax = plt.subplots()
		lines = [ax.plot([], [])[0] for i in self.accounts]

		plt.ylabel('$ Equity')
		plt.title("Equity Balances")
		plt.legend([acc.name for acc in self.accounts])

		# Function to update the plot
		def update_plot(data, line):
			if len(data) < 2:
				line.set_xdata([0, 1, 2])
				v = 0 if len(data) == 0 else data[0]
				line.set_ydata([v, v, v])
			else:
				to_show = data[-60:]
				line.set_xdata(range(len(to_show)))
				line.set_ydata(to_show)

			ax.relim()
			ax.autoscale_view()
			fig.canvas.draw_idle()
			fig.canvas.flush_events()
			ax.relim()
			ax.autoscale_view()

		last_lengths = [len(acc.equity_history) for acc in self.accounts]

		async def check_for_updates():
			nonlocal last_lengths
			while True:
				await asyncio.sleep(0.1)  # Check every second
				fig.canvas.draw_idle()
				fig.canvas.flush_events()

				for i, acc in enumerate(self.accounts):
					data = acc.equity_history
					if len(data) != last_lengths[i]:
						last_lengths[i] = len(data)
						update_plot(data, lines[i])

		await check_for_updates()

	async def connect(self, timestamps):
		async with websockets.connect(self.url) as websocket:
			await self.send_data_requests(websocket)

			while True:
				response = await websocket.recv()
				if response.isnumeric(): # new tick
					self.new_tick(timestamps, datetime.now())
					continue

				data = json.loads(response)
				length = self.assets[data["asset"]].length
				self.append_data(data)

				if self.assets[data["asset"]].length == length: # no new data
					continue

				for callback in self.lookup[data["asset"]]:
					callback(self.assets[data["asset"]])

	async def loop(self, timestamps):
		tasks = []

		for timer in self.pipeline.tick_data_callback:
			tasks.append(asyncio.create_task(self.handle_tick_data(timer)))

		if self.pipeline.should_graph_realtime:
			tasks.append(asyncio.create_task(self.real_time_plot()))

		tasks.append(asyncio.create_task(self.connect(timestamps)))

		try:
			await asyncio.gather(*tasks)
		finally:
			for task in tasks:
				task.cancel()

	def run(self, timestamps):
		asyncio.run(self.loop(timestamps))
