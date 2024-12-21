from .trade_condition import TradeCondition
from .trading_result import TradingResult
from .position import Position
from .cash_block import CashBlock
from typing import Callable, List
from .asset import Asset
from .account import DemoAccount
import random
from rich.progress import Progress, TimeElapsedColumn
import copy


def no_requirement(positions : List[Position], block: CashBlock):
    return positions

def empty():
    pass

def _calculate_trades(trades: List[Position], block: CashBlock, ticks: int, trade_requirement: Callable, tick_function: Callable):
    transaction_history = []
    hist = []
    i = 0

    for timestamp in range(ticks):
        new_trades = []

        for j in range(i, len(trades)):
            trade = trades[j]
            if trade.buy_tick == timestamp:
                trade.asset.price = trade.buy_price
                new_trades.append(trade)
                continue
            break
        
        i = j

        for k in range(len(block.positions)-1, -1, -1):
            pos = block.positions[k]
            if pos.sell_tick == timestamp:
                block.sell(pos)

        for pos in trade_requirement(new_trades, block):
            block.buy(pos)
            transaction_history.append(pos)

        hist.append(block.equity)
        tick_function(timestamp)

    return hist, transaction_history


def run_conditions(trading_result : TradingResult, account: str, trade_condition: TradeCondition=None, trade_requirement : Callable=None, liquidity: float = 0):
    print("** Running conditions")
    if trade_requirement is None:
        trade_requirement = no_requirement

    if trade_condition is None:
        trade_condition = trading_result.trade_conditions[account]

    trades = copy.deepcopy(trading_result.get_transaction_history(account))
    block = CashBlock(liquidity if liquidity else trading_result.history[account][0], trade_condition=trade_condition)


    with Progress(*Progress.get_default_columns(), TimeElapsedColumn()) as progress:
        ticks = len(trading_result.timestamps)
        task = progress.add_task("[blue]Running conditions", total=ticks)
        hist, transaction_history = _calculate_trades(trades, block, ticks, trade_requirement, lambda t: progress.advance(task))

    acc = DemoAccount(name=account, liquidity=block.cash, trade_condition=trade_condition)
    return TradingResult(timestamps=trading_result.timestamps, history={account: hist}, transaction_history={account: [transaction_history]}, assets=trading_result.assets.values(), accounts=[acc], lookup_path=trading_result.lookup_path, load_assets=False)


def randomize_trades(trades):
    trades = copy.deepcopy(trades)


def monte_carlo(trading_result: TradingResult, account: str, trade_condition: TradeCondition=None, tests: int=100):
    if trade_condition is None:
        trade_condition = trading_result.trade_conditions[account]

    initial_cash = trading_result.history[account][0]
    original_trades = trading_result.get_transaction_history(account)

    results = []

    with Progress(*Progress.get_default_columns(), TimeElapsedColumn()) as progress:
        task = progress.add_task("[blue]Monte Carlo", total=tests)
        ticks = len(trading_result.timestamps)
        for i in range(tests):
            block = CashBlock(initial_cash, trade_condition)
            hist,transaction_history = _calculate_trades(randomize_trades(original_trades), block, ticks, no_requirement, empty)

            acc = DemoAccount(name=account, liquidity=block.cash, trade_condition=trade_condition)
            results.append(TradingResult(timestamps=trading_result.timestamps, history={account: hist}, transaction_history={account: [transaction_history]}, assets=trading_result.assets.values(), accounts=[acc]))


    for res in results:
        plt.plot(res.history[account])
    
    plt.show()
