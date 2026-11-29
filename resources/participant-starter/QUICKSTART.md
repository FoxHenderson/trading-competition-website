# Simulator quick start

Download the latest simulator from:
https://github.com/FoxHenderson/DUFS-trading-simulator-2026

Extract this starter beside main.py. Its files stay in strategy/.

1. Install Python 3.11 and the simulator root requirements.txt:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS/Linux use python3.11 and .venv/bin/python instead.

2. Wait for the round data in Data/. The current data folder is an admin
placeholder. At release, run git pull --ff-only or copy Data from a new ZIP.
Keep the main CSV and its matching _bots.csv together.

3. Edit strategy/examplealgo.py. Keep Trader.run(self, state), returning a
flat list of Order objects. The blank strategy returns [] and makes no trades.
Use positive integer prices; positive quantities buy and negative quantities sell.

4. Run from beside main.py, replacing the example path with the released filename:

```powershell
.\.venv\Scripts\python.exe main.py --round "Data/prices.csv" --algo strategy/examplealgo.py
```

The simulator prints PnL and opens charts. Always pass --round. Use --fx only
when the round specifically mentions it, otherwise it will not work.

5. Keep all your strategy code in one Python (.py) file and zip it.
For this starter, keep the code in strategy/examplealgo.py and package from
the simulator root:

```powershell
.\.venv\Scripts\python.exe strategy/package_submission.py
```

This writes strategy/submission.zip containing only examplealgo.py.
Email the ZIP to tsls95@durham.ac.uk and include your team name in the email.
