from datetime import datetime
import requests
import re


_timeframe_suffixes = {'m': 1, 'h': 60, 'd': 60 * 24, 'mo': 60 * 24 * 30}


def date_parser(date : str) -> datetime:
    formats = ["%Y-%m-%d", "%y-%m-%d", "%Y-%m-%d %H:%M", "%y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%y-%m-%d %H:%M:%S"]
    if isinstance(date, datetime):
        return date

    for frmt in formats:
        try:
            return datetime.strptime(date, frmt)
        except ValueError:
            pass
    raise ValueError("time format incorrect")


def parse_timeframe(timeframe):
    pattern = r'^(\d+)([a-zA-Z]+)$'
    
    match = re.match(pattern, timeframe)
    
    if not match:
        raise ValueError(f"Invalid format: '{timeframe}'")
    
    # Extract the number and suffix
    number = int(match.group(1))
    suffix = match.group(2)
    
    # Check if the suffix is valid
    if suffix not in _timeframe_suffixes:
        raise ValueError(f"Invalid suffix: '{suffix}'")
    
    return number * _timeframe_suffixes[suffix]


def parse_path(path):
    try:
        symbol, timeframe, start, end = path.strip(".csv").split(" ")

        start = datetime.strptime(start, "%Y-%m-%d-%H-%M")
        end = datetime.strptime(end, "%Y-%m-%d-%H-%M")

        return symbol, timeframe, start, end
    except ValueError as e:
        return "", "", "", ""

def get_name(path):
    return path.split(" ")[0].split("/")[-1]
