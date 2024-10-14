from .trade_condition import TradeCondition
from .trading_result import TradingResult
from .position import Position
from .cash_block import CashBlock
from typing import Callable, List
from .asset import Asset
from .account import DemoAccount
from rich.progress import Progress, TimeElapsedColumn
import copy


def no_requirement(positions : List[Position], block: CashBlock):
    return positions


def run_conditions(trading_result : TradingResult, account: str, trade_condition: TradeCondition=None, trade_requirement : Callable=None, liquidity: float = 0):
    print("** Running conditions")
    if trade_requirement is None:
        trade_requirement = no_requirement

    if trade_condition is None:
        trade_condition = trading_result.trade_conditions[account]

    trades = copy.deepcopy(trading_result.get_transaction_history(account))
    block = CashBlock(liquidity if liquidity else trading_result.history[account][0], trade_condition=trade_condition)

    hist = []

    transaction_history = []
    active_trades = []

    i = 0

    with Progress(*Progress.get_default_columns(), TimeElapsedColumn()) as progress:
        task = progress.add_task("[blue]Running conditions", total=len(trading_result.timestamps))
        for timestamp in range(len(trading_result.timestamps)):
            progress.update(task, advance=1)
            new_trades = []

            for j in range(i, len(trades)):
                trade = trades[j]
                if trade.buy_tick == timestamp:
                    trade.asset.price = trade.buy_price
                    new_trades.append(trade)
                    continue
                break

            i = j

            for pos in block.positions.copy():
                if pos.sell_tick == timestamp:
                    block.sell(pos)

            for pos in trade_requirement(new_trades, block):
                block.buy(pos)
                transaction_history.append(pos)

            hist.append(block.equity)

    acc = DemoAccount(name=account, liquidity=block.cash, trade_condition=trade_condition)
    return TradingResult(timestamps=trading_result.timestamps, history={account: hist}, transaction_history={account: [transaction_history]}, assets=trading_result.assets.values(), accounts=[acc], lookup_path=trading_result.lookup_path, load_assets=False)
