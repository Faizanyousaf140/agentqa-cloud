import json
import os
from urllib.request import urlopen


def total(quantity):
    with urlopen(f"{os.environ['QA_DEMO_ORIGIN']}/quote?quantity={quantity}", timeout=3) as response:
        return json.load(response)["total_cents"]


def test_checkout_total():
    assert total(2) == 2900, "Two $12.00 items plus $5.00 shipping should total $29.00"


def test_empty_cart_total():
    assert total(0) == 0, "An empty cart should total $0.00"
