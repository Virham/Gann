from .parsing import date_parser, parse_timeframe, parse_path
from .files import HOST
from datetime import datetime, timedelta
from .asset import Asset, OrderFlowAsset
from io import StringIO
from typing import Dict
import pandas as pd
import yfinance
import requests
import asyncio
import json
import time
import re
import os


URL = f"http://{HOST}:5000"


class DownloadError(Exception):
	pass

class DataRequirement:
	assets = {}

	def __init__(self, symbols, timeframes, fill_gaps=False):
		self.symbols = symbols if isinstance(symbols, list) else [symbols]
		self.timeframes = timeframes if isinstance(timeframes, list) else [timeframes] * len(self.symbols)

		# raises errors if timeframes invalid
		for timeframe in self.timeframes:
			parse_timeframe(timeframe)

		self.fill_gaps = fill_gaps

		if len(self.symbols) != len(self.timeframes):
			raise IndexError("Not same amount of symbols as timeframes specified")

	@property
	def length(self) -> int:
		return len(self.symbols)

class Realtime:
	realtime = True

class Historical:
	realtime = False


class RealtimeData(Realtime, DataRequirement):
	def __init__(self, symbols, timeframes, initial_datapoints=0, fill_gaps=False):
		super().__init__(symbols, timeframes, fill_gaps=fill_gaps)
		self.initial_datapoints = initial_datapoints


class HistoricalData(Historical, DataRequirement):
	def __init__(self, symbols, timeframes, start_date, end_date):
		super().__init__(symbols, timeframes)
		self.trading_cache = os.path.join(os.path.expanduser("~"), ".trading_cache")

		self.start = date_parser(start_date)
		self.end = date_parser(end_date)

	def get_paths(self):
		paths = []
		for i in range(self.length):
			paths.append(self.get_path(i))
		
		return paths

	def get_path(self, index):
		symbol = self.symbols[index]
		timeframe = self.timeframes[index]

		start = datetime.strftime(self.start, "%Y-%m-%d-%H-%M")
		end = datetime.strftime(self.end, "%Y-%m-%d-%H-%M")

		return f"{symbol} {timeframe} {start} {end}"

	def get_asset(self, index, p):
		path = os.path.join(self.trading_cache, f"{p}.csv")

		symbol = self.symbols[index]
		timeframe = self.timeframes[index]

		if os.path.exists(path):
			if len(self.symbols) <= 10:
				print("** Loading: %s" % symbol)
			asset = Asset(path)
			asset.name = symbol

			return asset

		# trying to see if range is in other file
		generated = self._try_generate(p, symbol, timeframe)
		if generated:
			return generated

		print("** Downloading: %s" % symbol)
		asset = self._download_from_server(path, symbol, timeframe)
		asset.save()

		return asset

	def _try_generate(self, path, symbol, timeframe) -> bool:
		for file in os.listdir(self.trading_cache):
			if not file.endswith(".csv"):
				continue

			f_symbol, f_timeframe, f_start, f_end = parse_path(file)

			if f_symbol != symbol:
				continue

			f_timeframe = parse_timeframe(f_timeframe)
			p_timeframe = parse_timeframe(timeframe)

			if f_timeframe > p_timeframe:
				continue

			if f_start > self.start:
				continue
			
			if f_end < self.end:
				continue

			print("** Generating %s" % symbol)
			return self._generate(f"{self.trading_cache}/{path}.csv", f"{self.trading_cache}/{file}", symbol, p_timeframe, f_timeframe)

	def _generate(self, path, base_path, symbol, timeframe, f_timeframe):
		size = os.path.getsize(base_path)

		with open(base_path, "r") as f:
			columns = f.readline().strip()
			datetime_index = columns.split(",").index("Datetime")
			lower = f.tell()
			start = self._get_closest(f, self.start.strftime("%Y-%m-%d %H-%M"), lower, size, datetime_index)
			end = self._get_closest(f, self.end.strftime("%Y-%m-%d %H-%M"), lower, size, datetime_index)
			f.seek(start)
			data = f.read(end - start)

		with open(path, "w") as f:
			f.write(f"{columns}\n{data}")
	
		asset = Asset(path)
		asset.name = symbol
		df = asset.data

		if timeframe != f_timeframe: # aggeregate
			asset.aggregate(timeframe)
			asset.save()

		return asset

	# binary searching for timestamps instead of reading entire file
	def _get_closest(self, f, timestamp, lower, upper, dt_index) -> int:
		middle = upper // 2
		middle_line = 0

		while True:
			f.seek(middle)
			middle_line, found_timestamp = self._get_timestamp(middle, f, dt_index)
			if found_timestamp == timestamp:
				return middle_line

			elif found_timestamp > timestamp:
				upper = middle
			else:
				lower = middle

			if upper - lower <= 10: # exact match doesn't exist, find closest
				return self._get_timestamp(middle, f, dt_index)[0]

			middle = (lower + upper) // 2

	def _get_timestamp(self, pos, f, dt_index):
		while pos != -1:
			f.seek(pos)
			byte = f.read(1)
			if byte == "\n":
				break
			
			pos -= 1
		
		f.seek(pos + 1)
		return pos + 1, f.readline().split(",")[dt_index].strip()

	def _download_from_server(self, path, symbol, timeframe):
		start = self.start.strftime("%Y-%m-%d %H:%M")
		end = self.end.strftime("%Y-%m-%d %H:%M")

		response = requests.get(url="%s/data" % URL, params={
			"asset": symbol,
			"start": start,
			"end": end,
			"timeframe": timeframe
		})

		if "html" in response.text:
			print(response.text)
			raise DownloadError("Server error")

		obj = json.loads(response.text)
		if "error" in obj:
			raise DownloadError(obj["error"])
		elif len(obj) == 0:
			raise DownloadError("No data")

		return Asset(name=symbol, path=path, dataframe=pd.read_json(StringIO(response.text)))

	def get(self) -> Dict[str, Asset]:
		if not os.path.exists(self.trading_cache):
			os.mkdir(f"{self.trading_cache}")

		assets = {}
		printed = False

		for i in range(self.length):
			p = self.get_path(i)

			if p in DataRequirement.assets:
				asset = DataRequirement.assets[p]

			else:
				if len(self.symbols) > 10 and not printed: # if less than 10 assets loading, printing individually
					printed = True
					print("** Loading %s - %s" % (self.start, self.end))

				asset = self.get_asset(i, p)
				DataRequirement.assets[p] = asset

			assets[asset.name] = asset

		return assets


class TickData(Realtime):
	def __init__(self, days=0, hours=0, minutes=0, seconds=0):
		self.days = days
		self.hours = hours
		self.minutes = minutes
		self.seconds = seconds
		self.total_seconds = ((self.days * 24 + self.hours) * 60 + self.minutes) * 60 + self.seconds

		self.last : datetime = self.get_date()
		self.tick = -1

	def get_date(self):
		now = datetime.now()
		diff = timedelta(microseconds=now.microsecond)

		if self.total_seconds % 60 == 0:
			diff += timedelta(seconds=now.second)

		if self.total_seconds % (60 * 60) == 0:
			diff += timedelta(minutes=now.minute)
		
		if self.total_seconds % (60 * 60 * 24) == 0:
			diff += timedelta(hours=now.hour)
		
		return now - diff

	def is_next_tick(self, now):
		secs = round((now - self.last).total_seconds())
		return secs >= self.total_seconds

	def get_next_seconds(self) -> int:
		now = datetime.now()
		seconds = 1 - now.microsecond / 1_000_000
		
		until_minute = 60 - now.second
		until_hour = (60 - now.minute) * 60
		until_day = (24 - until_hour) * 3600

		if self.days:
			seconds += until_day + (self.days - 1) * 3600 * 24

		if self.hours:
			seconds += until_hour + (self.hours - 1) * 3600
		
		if self.minutes:
			seconds += until_minute + (self.minutes - 1) * 60
		
		if self.seconds:
			seconds += self.seconds - 1

		return seconds

	async def wait(self):
		while True:
			await asyncio.sleep(self.get_next_seconds())
			self.tick += 1
			yield self.tick


class FolderData(Historical, DataRequirement):
	def __init__(self, folder, fill_gaps=False):
		self.folder = os.path.expanduser(folder)

		syms = self.get_symbols()
		super().__init__(syms, "1m", fill_gaps=fill_gaps)
		self.asset_type = Asset

	def get_symbols(self):
		symbols = []

		for filename in os.listdir(self.folder):
			symbols.append(filename.strip(".csv"))

		return symbols

	def get(self):
		assets = {}
		has_loaded = False

		for p in self.get_paths():
			if p in DataRequirement.assets:
				asset = DataRequirement.assets[p]

			else:
				if not has_loaded:
					print("** Loading %s" % self.folder)
					has_loaded = True
				
				asset = self.asset_type(p)
				DataRequirement.assets[p] = asset

			assets[asset.name] = asset
		
		return assets

	def get_paths(self):
		return [f"{self.folder}/{filename}" for filename in os.listdir(self.folder)]


class OrderflowData(FolderData):
	def __init__(self, folder):
		super().__init__(folder)
		self.asset_type = OrderFlowAsset
 
 
def add_to_req_cache(assets: list[Asset]):
	for asset in assets:
		path = asset.path.removesuffix(".csv").split("/")[-1]
		DataRequirement.assets[path] = asset
