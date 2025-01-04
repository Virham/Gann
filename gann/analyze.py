from .position import Position, Long, Short
from .trading_result import TradingResult
from datetime import timedelta, datetime
from .indicators import Indicator, EMA
from .asset import Asset, FakeAsset
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from typing import List
from .parsing import parse_timeframe
import pandas as pd
import numpy as np
import math


def print_info(data : TradingResult):
    for account in data.get_accounts():
        print(f"\n\n{account}")
        print("-"*len(account))


        hist = data.history[account]
        trans_hist = data.get_transaction_history(account)
        equity = hist[-1]
        drawdown = calculate_drawdown(hist)
        max_drawdown = max(drawdown, key=lambda x: abs(x))
        percentage = (equity / hist[0] - 1) * 100
        
        years = (data.timestamps[-1] - data.timestamps[0]).days / 365.25
        years = years if years else 1
        yearly_percentage = ((percentage / 100 + 1) ** (1 / years) - 1) * 100
        avg_drawdown = sum(drawdown) / len(drawdown)
        print("Equity: %.2f" % equity)
        print("Profit $: %.2f" % (equity - hist[0]))
        print(f"Profit %: {percentage : .2f}%")
        print(f"Yearly %: {yearly_percentage : .2f}%\n")

        print(f"Maximum drawdown: {max_drawdown : .2f}%")
        print("Profit/max drawdown: %.2fx" % (percentage / abs(max_drawdown) if max_drawdown else 1))
        print(f"Average drawdown: {avg_drawdown : .2f}%")
        print("Profit/avg drawdown: %.2fx\n" % (percentage / abs(avg_drawdown) if max_drawdown else 1))
        print_longest_drawdown(data, drawdown)
        print_average_drawdown(data, hist)

        hitrate = calculate_hitrate(trans_hist)[-1] if len(trans_hist) else 0
        wins = round(len(trans_hist) * hitrate / 100)
        losses = round(len(trans_hist) * (1 - hitrate / 100))
        average_gain, average_loss, gains, loss, gains_x, loss_x = calculate_average_gain_loss(trans_hist)
        avg_gain = sum(average_gain) / (len(average_gain) if len(average_gain) else 1)
        avg_loss = sum(average_loss) / (len(average_loss) if len(average_loss) else 1)
        gain_loss_ratio = 0
        if avg_gain == 0:
            gain_loss_ratio = -avg_loss
        if avg_loss == 0:
            gain_loss_ratio = avg_gain
        else:
            gain_loss_ratio = avg_gain / avg_loss if avg_gain > avg_loss else -avg_loss / avg_gain

        expected_gain = hitrate / 100 * avg_gain - (1 - hitrate / 100) * avg_loss

        print("\nTrades: %d" % (len(trans_hist)))
        print(f"Wins: {wins}")
        print(f"Losses: {losses}")
        print(f"\nHitrate: {hitrate : .2f}%")
        print("Average gain %.3f" % avg_gain)
        print("Average loss: %.3f" % avg_loss)
        print("gain/loss ratio: %.2fx" % gain_loss_ratio)
        if expected_gain > 0.001:
            print(f"Expected gain per trade: {expected_gain : .3f}%")
        else:
            print(f"Expected gain per trade: {expected_gain}%")
        
        #MEDIAN GAIN/MEIDAN LOSS
        median_gain = np.median(gains)
        median_loss = np.median(loss)
        print(f'Median gain: {median_gain: .3f}%')
        print(f'Median loss: {-median_loss: .3f}%')
        print(f'Median Gain/Loss Ratio: {median_gain / (median_loss if median_loss else 1): .3f}')

        #MAX GAIN MAX LOSS
        max_gains = max([0, *gains])
        max_losses = -max([0, *loss])
        print(f'Max gain: {max_gains : .3f}%')
        print(f'Max loss: {max_losses: .3f}%')
        print(f'Max gain/loss ratio: {max_gains / (abs(max_losses) if max_losses else 1): .3f}')

        # risk_free_rate = 0.023
        # sharpe_ratio = calculate_sharpe_ratio(trans_hist, risk_free_rate)
        # print("Sharpe: ", sharpe_ratio)
        # sortino_ratio = calculate_sortino_ratio(trans_hist, risk_free_rate)
        # print("Sortino: ", sortino_ratio)

        volatility = calculate_volatility([h / hist[0] for h in hist])

        print("Volatility: ", volatility)
        sharpe = (yearly_percentage ** (1 / 365.25) / volatility) # i don't know if this is correct or not
        print("Sharpe ratio: %s" % sharpe) # calculate_sharpe_ratio(volatility / hist[0], (yearly_percentage / 100), 0.05))

def calculate_sharpe_ratio(volatility, annualized_return, risk_free_rate):
    return (annualized_return - risk_free_rate) / volatility


def calculate_sortino_ratio(transaction_history, risk_free_rate):
    history = []

    for transaction in transaction_history:
        
        profit = 0
        if transaction.buy_price == 0 or transaction.sell_price == 0:
            print("NOO")
        if transaction.is_long:
            profit = transaction.sell_price - transaction.buy_price
        else:
            profit = transaction.buy_price - transaction.sell_price
     
        history.append(profit)

    # Calculate average return and downside deviation
    avg_return = np.mean(history)
    downside_returns = [r for r in history if r < 0]
    downside_deviation = np.std(downside_returns)

    # Calculate Sortino ratio
    sortino_ratio = (avg_return - risk_free_rate) / downside_deviation

    return sortino_ratio

def calculate_volatility(equity):
    volatility = np.std(equity)
    return volatility

def print_longest_drawdown(data, drawdown):
    ticks, start_date, end_date = calculate_longest_drawdown(data, drawdown)
    seconds = (end_date - start_date).total_seconds() if (end_date and start_date) else 0

    print(f"Longest drawdown period:")
    print("(%s - %s)" % (start_date, end_date))
    print_seconds(seconds)


def print_average_drawdown(data : TradingResult, history):
    average_period = calculate_average_drawdown_period(history)
    seconds = []

    for period in average_period:
        start_t = data.timestamps[period[0]]
        end_t = data.timestamps[period[1]]
        diff_seconds = (end_t - start_t).total_seconds()
        seconds.append(diff_seconds)
    
    average = max(0, np.average(seconds))
    median = max(0, np.median(seconds))

    print("Average drawdown period:")
    print_seconds(average)
    print("Median drawdown period:")
    print_seconds(median)

def print_seconds(seconds):
    minutes = (seconds // 60) % 60
    hours = (seconds // 3600) % 24
    days = (seconds // 86400)
    print("%d days, %d hours, %d minutes" % (days, hours, minutes))


def calculate_longest_drawdown(data : TradingResult, drawdown):
    longest = 0
    current = 0
    start_date = None
    end_date = None
    current_date = None


    for i, t in enumerate(drawdown):
        if t == 0:
            if current > longest:
                longest = current
                start_date = current_date
                end_date = data.timestamps[i]

            current = 0
            current_date = data.timestamps[i + 1] if i + 1 < len(drawdown) else data.timestamps[i]
            continue

        current += 1
    
    if current > longest:
        longest = current
        start_date = current_date
        end_date = data.timestamps[-1]

    return (longest, start_date, end_date)


def graph_equity(data : TradingResult, new_window=True, logarithmically=False, use_dates=True):
    if new_window:
        plt.figure("Equity")

    baseline = 0

    for account in data.get_accounts():
        plotter = plt.semilogy if logarithmically else plt.plot
        plotter(data.timestamps if use_dates else range(len(data.history[account])), data.history[account])
        baseline = data.history[account][0]

    plt.axhline(y=baseline, ls="--", color="red")
    plt.legend([*[trader for trader in data.get_accounts()], "Starting investment"])
    plt.ylabel("Equity")
    plt.xlabel("Time")
    plt.xticks(rotation=20)

def overlay_heatmap(data : TradingResult):
    hours = np.array([time.hour for time in data.timestamps])
    plt.imshow(hours.reshape(1, -1), cmap='hot', aspect='auto', extent=[*plt.xlim(), *plt.ylim()], alpha=0.2)


def calculate_hitrate(transaction_history : List[Position]):
    win = 0
    loss = 0

    history = []

    for transaction in transaction_history:
        side = (transaction.is_long * 2 - 1)
        if transaction.buy_price == 0 or transaction.sell_price == 0:
            print("NOO")
        
        if transaction.buy_price == transaction.sell_price:
            continue
        if side * transaction.buy_price < side * transaction.sell_price:
            win += 1
        else:
            loss += 1
     
        history.append((win / (win + loss) * 100))

    return history

def graph_hitrate(data : TradingResult, account : str):
    plt.figure("Hitrate")
    plt.plot(calculate_hitrate(data.get_transaction_history(account)))

def graph_winrate_rr(data : TradingResult, account : str):
    plt.figure("Gain-Loss Ratio")
    average_gains, average_losses, gains, losses, gains_x, losses_x = calculate_average_gain_loss(data.get_transaction_history(account))

    average_gain_loss_ratio = [average_gains[i] / average_losses[i] for i in range(min(len(average_gains), len(average_losses)))]  # Calculate average gain-loss ratio

    plt.plot(gains_x[:len(average_gain_loss_ratio)], average_gain_loss_ratio)  # Plot the average gain-loss ratio against x values

    plt.xlabel('Time')
    plt.ylabel('Gain-Loss Ratio')
    plt.title('Gain-Loss Ratio Over Time')
    plt.show()

    
def calculate_time_interval(asset: Asset, remove_threshold=0):
    timeframe = parse_timeframe(asset.timeframe)
    diff = [(asset.datetime[i] - asset.datetime[i-1]).total_seconds() / 60 / timeframe for i in range(1, asset.length)]

    if remove_threshold:
        diff = [d for d in diff if d < remove_threshold]
    
    return diff


def graph_time_interval(asset: Asset, remove_threshold=0):
    plt.figure(f"Interval: {asset.name}")
    diff = calculate_time_interval(asset, remove_threshold)

    plt.plot(diff)
    
    plt.title(asset.name)
    plt.legend([f"Interval: {asset.timeframe}"])


def graph_MA_hitrate(history, average, new_window=True):
    if new_window:
        plt.figure(f"Hitrate MA{average}")


def calculate_average_gain_loss(transaction_history : list[Position]):
    gains = []
    gains_x = []
    average_gains = []
    total_gains = 0

    loss_x = []
    loss = []
    average_loss = []
    total_losses = 0

    for i, transaction in enumerate(transaction_history):
        if transaction.is_long:
            gain = 100 * ((transaction.sell_price / transaction.buy_price) - 1)
            if gain > 0:
                gains.append(gain)
                total_gains += gain
                average_gains.append(total_gains / len(gains))
                gains_x.append(i)
            else:
                loss.append(-gain)
                total_losses += -gain
                average_loss.append(total_losses / len(loss))
                loss_x.append(i)

        else:
            gain = 100 * ((transaction.buy_price / transaction.sell_price) - 1)
            if gain > 0:
                gains.append(gain)
                total_gains += gain
                average_gains.append(total_gains / len(gains))
                gains_x.append(i)
            else:
                loss.append(-gain)
                total_losses += -gain
                average_loss.append(total_losses / len(loss))
                loss_x.append(i)

    return average_gains, average_loss, gains, loss, gains_x, loss_x


def graph_average_gain_loss(data : TradingResult, trader : str):
    plt.figure("Gain, Loss")
    average_gains, average_loss, gains, loss, gains_x, loss_x = calculate_average_gain_loss(data.get_transaction_history(trader))

    plt.plot(gains_x, gains)
    plt.plot(loss_x, loss)
    plt.plot(gains_x, average_gains)
    plt.plot(loss_x, average_loss)

    plt.legend(["Gains", "Losses", "Average Gains", "Average Losses"])

def calculate_average_drawdown_period(history):
    high = -math.inf
    periods = []
    start = 0

    for i, day in enumerate(history):
        if day > high:
            high = day
            if start == i:
                continue
            periods.append((start, i))
            start = i
    
    # add last
    if history[-1] < high:
        periods.append((start, len(history) - 1))
    
    return periods

def calculate_drawdown(holding):
    high = -math.inf
    values = []

    for day in holding:
        if day > high:
            high = day

        drawdown_percentage = (day - high) / high * 100
        values.append(min(drawdown_percentage, 0))
    return values

def graph_maximum_drawdown(data : TradingResult):
    plt.figure("Maximum drawdown")
    graphs = []

    for account in data.get_accounts():
        drawdown = calculate_drawdown(holding=data.history[account])
        graphs.append(plt.plot(drawdown)[0])
        plt.fill_between(x=range(len(drawdown)), y1=0, y2=drawdown, where=np.array(drawdown) < 0, alpha=0.5)

    plt.ylabel("%")
    plt.legend(graphs, data.get_accounts())


def graph_indicators(asset : Asset, indicators : List[Indicator] =[], use_dates=False, logarithmically=False, include_price=True):
    plt.figure()

    t = asset.datetime if use_dates else [i for i in range(asset.length)]
    plotter = plt.semilogy if logarithmically else plt.plot
    legends = []

    if include_price:
        legends.append(asset.name)
        plotter(t, asset.close)

    for indicator in indicators:
        plotter(t, [indicator.get(asset, day) for day in range(asset.length)])
        legends.append(indicator.name)

    plt.legend(legends)
    plt.xticks(rotation=20)


def graph_transactions(data : TradingResult=None, account : str=None, history=None, include_lines=False, use_dates=False):
    prev_index = -1
    history = data.get_transaction_history(account) if history is None else history
    for transaction in history:
        buy_color = "green" if type(transaction) == Long else "red"
        sell_color = "red" if type(transaction) == Long else "green"
        buy_size = 7
        if transaction.buy_index == prev_index:
            buy_size = 5
        prev_index = transaction.sell_index

        start_x = transaction.buy_index
        end_x = transaction.sell_index

        if use_dates:
            start_x = transaction.asset.datetime[start_x] # asset.datetime[transaction.buy_index]
            end_x = transaction.asset.datetime[end_x] # asset.datetime[transaction.sell_index]

        plt.plot([start_x], [transaction.buy_price], marker="o", color=buy_color,markersize=buy_size, alpha=0.8)
        plt.plot([end_x], [transaction.sell_price], marker="o", color=sell_color, markersize=7, alpha=0.8)

        if include_lines:
            plt.plot([start_x, end_x], [transaction.buy_price, transaction.sell_price], color=buy_color)


def sort_transactions(transaction_history : List[Position], sorting):
    stocks = {}
    for transaction in transaction_history:
        ticker = transaction.asset.name
        if ticker not in stocks:
            stocks[ticker] = []

    stocks[ticker].append(transaction)

    return sorted([transactions for transactions in stocks.values()], key=sorting)


def graph_active_transactions(transaction_history : List[Position], amount, indicators):
    transaction_history = sort_transactions(transaction_history, lambda t: -len(t))

    for i in range(min(amount, len(transaction_history))):
        stock = transaction_history[i][0].stock
        graph_indicators(stock, indicators)
        graph_transactions(transaction_history[i])


def graph_losing_transactions(transaction_history : List[Position], amount, indicators):
    def sort_losing(history):
        total_gain = 0
        if len(history) == 0:
            return total_gain

        for transaction in history:
            total_gain += transaction.get_returns()

        return -total_gain / len(history)

    transaction_history = sort_transactions(transaction_history, sort_losing)

    for i in range(min(amount, len(transaction_history))):
        stock = transaction_history[i][0].asset
        graph_indicators(stock, indicators)
        graph_transactions(history=transaction_history[i])


def graph_returns(data : TradingResult, trader):
    average_gains, average_loss, gains, loss, gains_x, loss_x = calculate_average_gain_loss(data.get_transaction_history(trader))
    neg_loss= [ -x for x in loss] #Invert list to negative values
    stock_returns = gains + neg_loss
    
    sorted_returns = sorted(stock_returns)

    
    positive_returns = [abs(r) if r < 0 else r for r in sorted_returns]

    indices = np.arange(len(stock_returns))
    
    colors = ['red' if r < 0 else 'green' for r in sorted_returns]

    plt.figure(trader)
    
    plt.bar(indices, positive_returns, color=colors)
    plt.xticks([])

    plt.ylabel('%')
    plt.title('Gains/Losses på trades')


def overlay_news(currency, news_list):
    for news in news_list:
        if news[0] not in currency:
            continue
        if news[1] == "All Day":
            continue

        date = news[1]
        plt.axvline(x=date, color="r", linestyle="--", alpha=0.2)


def calculate_sqn(d):
    # d = data.history[trader]
    percentages = [d[i] / d[i-1] - 1 for i in range(1, len(d))]

    # Calculate mean return
    mean_return = np.mean(percentages)
    
    # Calculate standard deviation of returns
    std_dev = np.std(percentages)
    
    # Calculate number of trades
    num_trades = len(percentages)
    # Calculate SQN | chatGPT, might work might not
    sqn = (mean_return / std_dev) * np.sqrt(num_trades) if std_dev else 0
    
    return sqn


def grouped_transactions(history):
    result = {}

    for pos in history:
        if pos.asset.name not in result:
            result[pos.asset.name] = []
        result[pos.asset.name].append(pos)
    
    return list(result.values())


def graph_transactions_individually(data : TradingResult, trader : str, indicators=[], amount=-1, use_dates=True, assets=None):
    history = data.get_transaction_history(trader)
    amount = len(history) if amount == -1 else amount

    grouped = grouped_transactions(history)
    if assets:
        grouped = [g for g in grouped if g[0].asset.name in assets]

    for i in range(min(len(grouped), amount)):
        graph_indicators(grouped[i][0].asset, indicators, use_dates=use_dates)
        graph_transactions(history=grouped[i], use_dates=use_dates)


def is_time_interval(asset: Asset, index: int, offset: int, interval: float):
    """
    offset: positive for future skip and negative for current skip
    interval: in seconds
    """
    return abs((asset.datetime[index] - asset.datetime[index + offset]).total_seconds()) >= interval


def get_next_time_interval(asset: Asset, start: int, offset: int, interval: float):
    for i in range(start, asset.length - offset):
        if is_time_interval(asset, i, offset, interval):
            return i


def get_properties(assets: list[Asset], asset_handler: callable, columns: list[str]):
    data = {}

    for asset in assets:
        data[asset] = {}
        for c in columns:
            data[asset][c] = []

        asset_handler(asset, data[asset])

    return data


def graph_interval_returns(data : TradingResult, trader : str, interval, low, include_line=False):
    hist = data.history[trader]
    timestamps = data.timestamps

    years = []
    dates = []
    last_index = 0
    diff = 0

    for i in range(1, len(hist)):
        diff += (timestamps[i] - timestamps[i - 1]).seconds / 86400 # seconds in a day

        if diff >= interval:
            diff = math.fmod(diff, interval)

            yr =(hist[i] / hist[last_index] - 1) * 100
            years.append(yr)
            t = timestamps[i]
            dates.append(t.year + t.day / 365)
            last_index = i

    c = ["red", "lightcoral", "palegreen", "green"]
    colors = [c[max(min(round(year // low) + 2, 3), 0)] for year in years]

    plt.figure()

    x = [i for i in range(len(dates))]

    plt.bar(x, years, color=colors)
    plt.axhline(color="red", linestyle="--")
    plt.title(trader)

    if include_line:
        ema = EMA(5)
        year_obj = FakeAsset(years)
        line = [ema.get(year_obj, i) if i > 5 else year_obj.close[i] for i in range(year_obj.length)]
        plt.plot(x, line, color="cyan", linewidth=2, path_effects=[pe.Stroke(linewidth=4, foreground='black'), pe.Normal()])


def graph_yearly_returns(data : TradingResult, trader : str, include_line=False):
    graph_interval_returns(data, trader, 365.25, 10, include_line)

def graph_monthly_returns(data : TradingResult, trader : str, include_line=False):
    graph_interval_returns(data, trader, 30.437, 1.5, include_line)

def graph_weekly_returns(data : TradingResult, trader : str, include_line=False):
    graph_interval_returns(data, trader, 7, 0.5, include_line)

def show_graphs():
    try:
        plt.show()
    except KeyboardInterrupt:
        pass
