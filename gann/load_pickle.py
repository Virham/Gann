import pickle
from .data_requirement import add_to_req_cache


def load_pickle_assets(path):
    with open(path, "rb") as f:
        assets = pickle.load(f)
    add_to_req_cache(assets.values())

    return assets

    