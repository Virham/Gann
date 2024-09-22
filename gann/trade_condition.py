from .account import Account
from typing import Callable
from .position import Position


class TradeCondition:
    def __init__(self, account: Account=None, commission=0, leverage=1):
        if account:
            self.commission = account.commission
            self.leverage = account.leverage
            return

        self.commission = commission
        self.leverage = leverage


def no_requirement(trade : Position):
    return True


def run_conditions(trading_result, account: str, trade_condition: TradeCondition=None, trade_requirement : Callable=None):
    if trade_requirement is None:
        trade_requirement = no_requirement

    if trade_condition is None:
        trade_condition = trading_result.trade_conditions[account]
    
    trades = trading_result.get_transaction_history(account)

    liquidity = trading_result.history[account][0]

    hist = [liquidity]

    for trade in trades:
        if trade_requirement(trade):
            liquidity -= trade.signed_size()
            liquidity += trade.get_returns() * trade.signed_size()
            hist.append(liquidity)

    print(liquidity)
    return hist
