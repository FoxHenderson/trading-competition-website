"""Blank strategy; add your own logic before submitting."""
from datamodel import Order, State


class Trader:
    def run(self, state: State) -> list[Order]:
        # Return Order(product, positive_integer_price, signed_integer_quantity).
        # In FX mode, positions/limits are currencies and quantities are lots.
        return []
