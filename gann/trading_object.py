from datetime import datetime
import pandas as pd
from .parsing import get_name
import numpy as np



class TradingObject:
    def __init__(self, path="", data=None, name=None):
        self.name = name if name else get_name(path)
        self.data = data if data is not None else pd.read_csv(path, parse_dates=["Datetime"])
        self.path = path
        self.index = 0

    def _get_name(self, path) -> str:
        p = path.split("/")[-1]

        if ".trading_cache" in path:
            return p.split("-")[0]
 
        return p.strip(".csv")

    def __hash__(self):
        return hash(self.name)

    def save(self):
        if not self.path:
            raise AttributeError("No path.")
        
        self.data.to_csv(self.path, index=False)

    def _get(self, i):
        try:
            return np.array(self.data[i])
        except Exception as e:
            return []


    def load(self):
        pass


    @property
    def length(self):
        return len(self.data)
