# Gann Framework


Dette rammeverket er for å lage og teste forskjellige trading strategier og gjøre det enkelt å analysere resultatene.
for å installere, bruk:
```bash 
pip install .
```
Mens du er inne i denne mappen.


## Bruk av de forskjellige klassene:
1. <a href="#pipelinen">TradingPipeline</a>

2. <a href="#account">Account</a>

3. <a href="#strategy">Strategy</a>

4. <a href="#asset">Asset</a>

5. <a href="#data-requirement">DataRequirement</a>

6. <a href="#indikator">Indicator</a>

7. <a href="#indikator">MoneyManager</a>

8. <a href="#trading-result">TradingResult</a>

<a href="#eksempel">Eksempel</a>

## Pipelinen
Pipelinen er brukt til å sette opp hvilke forskjellige strategier og funksjoner som skal kjøres i programmet og hva slags type data de trenger.
```python
class TradingPipeline(name="Pipeline", should_save=True, sell_everything=True)
```

* should_save gjør at programmet lagrer resultatet fra å kjøre pipelinen i en egen fil i en ny mappe kalt logs.
* sell_everything bestemmer om programmet skal selge alle posisjoner den har når programmet avsluttes.

```python
pipeline = TradingPipeline(should_save=False)
```

### Legge til steg
Du legger deretter callbacks og strategier til på pipelinen.
Det finnes noen forskjellige muligheter:
```python
def add(self, strategy : Strategy, data_requirement : DataRequirement, account : Account)
def add_callback(self, callback, data_requirement : DataRequirement)
def add_callback_once(self, callback, data_requirement : DataRequirement)
def add_tick_callback(self, callback)
```

* Add brukes for å legge til selve strategien du skal legge til
* add_callback brukes for å legge til en funksjon som en strategi, for eksempel for å hente ut spesiell data til strategien
* add_callback_once kjører en funksjon en gang på starten
* add_tick_callback kjører en gang hver gang man går over til et nytt minutt eller time osv.

### Kjøre pipelinen
Execute funksjonen kjører programmet og returnerer en TradingResult som kan sendes inn i forskjellige analyse funksjoner.
```python
data = pipeline.execute()
```


## Account
Account er en abstrakt klasse for forskjellig typer kontoer på forskjellig plattformer.
```python
class Account(liquidity: float, leverage: float=1, commision: float=0, name: str=None)
```

Dette er et eksempel på hvordan man kan bruke klassen til å definere en konto
```python
class MetaTraderPlatform(Account):
	def __init__(self) -> None:
		liquidity = 10_000
		leverage = 100
		commision = 0.00002

		super().__init__(liquidity, leverage, commision)
		self.base_url

	def buy(self, position : Position):
		id = 0
		for i in range(3):
			response = requests.post(self.base_url+"new_order", {
				"symbol": position.asset.name,
				"amount": position.asset.price * position.volume,
				"direction": "buy" if position.is_long else "sell"
			})

			id = int(response.text)
			position.data["id"] = id
			if id:
				return id
		return id

	def sell(self, position : Position):
		requests.post(self.base_url+"close_order", {
			"symbol": position.asset.name,
			"id": position.data["id"]

		})

		return True
```

Det er også en DemoAccount klasse for en lokal konto som brukes i backtesting.
Du kan legge til flere strategier på samme konto, men å fordele pengene på kontoene må du holde styr på selv.


## Strategy
Strategy er en abstrakt klasse for å definere nye strategier.
En strategi har tilgang til en rekke funksjoner og properties.

```python
def on_asset(self, asset : Asset)
def on_tick(self)
def on_start(self)
def on_end(self)
def buy(self, asset : Asset, long : bool, volume=1, target=0, stop_loss=0, price=0)
def sell(self, position : Position)
def sell_all(self)
def sell_all_asset(self, asset : Asset)
```
1. on_asset kalles hvert gang hver asset får ny pris data

2. on_tick kalles når dataen hopper til en nytt tidspunkt

3. on_start kalles en gang på starten av programmet

4. on_end kalles en gang på slutten av programmet

5. buy kjøper en asset
    * long sier om du kjøper en long eller short posisjon
    * volume er hvor mange du kjøper
    * target definerer target price, 0=udefinert, håndteres automatisk
    * stop_loss definerer stop loss price, 0=udefinert, håndteres automatisk
    * price kan overskrive hvilken pris du kjøper noe for

6. sell selger en posisjon
7. sell_all selger alle posisjoner
8. sell_all_asset selger alle posisjoner på en asset

## Asset
Asset er et objekt som håndterer en aksje o.l.
En asset er det du kan kjøpe og selge, og det du kan analysere med indikatorer og annet.

Prisen og indeksen settes automatisk av programmet og hentes ut ved .price og .index


## Data Requirement
DataRequirement klassen er en abstrakt klasse for å definere en type data programmet skal få inn.

Det finnes historiske og direkte DataRequirements. RealtimeData og TickData er direkte, HistoricalData og FolderData er for simulering av realtime.

Historiske datakrav lager et lookup table som forteller programmet når prisen på assets skal oppdateres og når forskjellig strategier og callbacks skal kalles.

```python
class HistoricalData(symbols, timeframes, start_date, end_date, interval="minute")
class RealtimeData(symbols, timeframes, initial_datapoints=0)
class FolderData(folder, fill_gaps=False)
class TickData(days=0, hours=0, minutes=0, seconds=0)
```

* HistoricalData henter data fra serveren og lagrer det i ~/.trading_cache, tar inn tickers, tidsintervaller, tidsperiode.
* RealtimeData henter direktedata fra serveren, gitt på samme måte som HistoricalData.
* FolderData henter data fra en mappe gitt ved csv filer, fill_gaps forteller om on_asset skal kalles for alle assets på hvert tick eller bare når en asset har fått ny data.
* TickData kalles on_tick i et gitt intervall, kalles alltid på nærmeste minutt, time osv. når brukt.


## Indikator
Indikatorer er forskjellig måter å transformere prisdata for å forstå utvikling bedre som momentum eller gjennomsnitter.

For å hente ut verdien kalles du IndicatorObjekt.get(asset) index kan også spesifiseres ellers brukes asset.index, indikatorer passer på å cache.

Det er mange indikatorer lagt til som RSI, EMA.

Å definere nye indikatorer er enkelt, calculate returnerer en verdi for hver verdi i asset.close.
```python
class Momentum(Indicator):
    def __init__(self, n):
        super().__init__(f"Mom{n}", "Close", min_length=n)
        self.n = n
 
    def calculate(self, asset):
        return ta.mom(pd.Series(asset.close), self.n)
```

Man kan også definere en CustomIndicator der man bare kalkulerer for en indeks om gangen.
```python
class TestIndicator(CustomIndicator):
    def __init__(self):
        super().__init__("Test", caching)
    def calculate(self, asset, tick):
        return 10
```

det er også en IndicatorChain klasse som tar inn en liste med indikatorobjekter og kjører på hverandres data fra venstre til høyre.

## Money Manager
MoneyManageren holder styr på hvor pengene til en konto blir satt av. En moneymanager kan allokere forskjellige blokker som har forskjellige prosentandeler av kontoen og tildele forskjellige strategier disse pengene for å forhindre andre strategier i å bruke hverandres penger.

```python
account = DemoAccount()
strategy = BuyLowSellHigh()
manager = MoneyManager(account)
manager.allocate(30).add_strategy(strategy)
```
Dette vil allokere 30% av pengene til account til strategy strategien.

En moneymanager håndterer automatisk buying_power verdien til hver strategi.

Du kan også bruke manager.rest som en blokk for å få den resterende prosentandelen igjen etter de andre blokkene.

## Trading Result
TradingResult er et objekt som man får av å kjøre pipelinen.

TradingResult inneholder tidsdata, kapitallhistorikk på hver konto, posisjonshistorikk på både kontoene og strategiene på kontoene.

Fra analyze modulen får man mange funksjoner for å analysere resultatet som graph_equity, graph_hitrate osv.
```python
print_info(data : TradingResult)
graph_average_gain_loss(data : TradingResult, trader : str)
```
trader er navnet på kontoen, funksjoner som print_info kjører på alle kontoene.


## Eksempel
```python
from trading_framework import *
import matplotlib.pyplot as plt


class BuyLowSellHigh(Strategy):
    def __init__(self):
        super().__init__()
        self.ema = EMA(30)


    def on_asset(self, asset : Asset):
        if asset in self.positions:
            pos = self.positions[asset][0]
            if pos.profit:
                self.sell(pos)
            
            elif self.tick - pos.buy_tick >= 50:
                self.sell(pos)
            
            return
        
        if asset.price < self.ema.get(asset):
            self.buy(asset, long=True, volume=self.buying_power / asset.price)


pipeline = TradingPipeline(should_save=False)

req = HistoricalData(
    symbols=["US100"],
    timeframes=[1],
    start_date="2018-01-01",
    end_date="2024-01-01"
)

pipeline.add(
    strategy=BuyLowSellHigh(),
    data_requirement=req,
    account=DemoAccount(name="Enkle penger")
)

pipeline.add(
    strategy=BuyAndHold(),
    data_requirement=req,
    account=DemoAccount(name="IndexFund")
)

data = pipeline.execute()

print_info(data)
graph_equity(data)
graph_maximum_drawdown(data)

graph_indicators(data.assets["US100"], [EMA(30)])

plt.show()
```

![alt text](media/setup.png)

![alt text](media/info.png)

![alt text](media/equity.png)

![alt text](media/drawdown.png)

![alt text](media/indicator.png)