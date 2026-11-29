# Team strategy

Keep all your strategy code in `examplealgo.py`, with `Trader.run(self, state)`
returning a flat list of Order objects. The blank strategy makes no trades.
For local testing, list extra packages in this folder's `requirements.txt`.

From the simulator root, test after data is released:

```sh
python main.py --round "Data/prices.csv" --algo strategy/examplealgo.py
```

Replace the example path with the released file. Use `--fx` only when the round
specifically mentions it, otherwise it will not work. Install the simulator's root `requirements.txt` first;
install extra packages with `python -m pip install -r strategy/requirements.txt`.

Package with `python strategy/package_submission.py`. This creates
`strategy/submission.zip` containing only `examplealgo.py`.
Email the ZIP to tsls95@durham.ac.uk and include your team name in the email.
