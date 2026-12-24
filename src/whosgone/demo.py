"""A made-up cohort in which a harmless looking dropna() removes the old.

Synthetic, seeded, and the same on every machine. Two in five people of 75 or
older never had the walking test, because they could not come to the clinic.
"""
import numpy as np
import pandas as pd

import whosgone


def cohort(n=6000, seed=20):
    rng = np.random.default_rng(seed)
    age = rng.normal(57, 15, n).clip(18, 96).round()
    old = age >= 75
    frail = (age - 57) / 15 + rng.normal(0, 1, n)
    return pd.DataFrame({
        "age": age,
        "sex": rng.choice(["female", "male"], n),
        "site": rng.choice(["north", "south", "harbour"], n, p=[.5, .3, .2]),
        "walk_test": np.where(rng.random(n) < np.where(old, .38, .063), np.nan, rng.normal(480, 90, n) - 60 * frail),
        "fell": rng.random(n) < 1 / (1 + np.exp(1.9 - .9 * frail)),
        "enrolled": rng.random(n) < .93,
    })


def main():
    people = cohort()
    print(f"{len(people):,} people, all synthetic.\n")
    with whosgone.watch(people, by={"age": [50, 75], "sex": None, "site": None}) as w:
        df = people[people["enrolled"]]
        df = df.dropna()
    before = people.loc[people["enrolled"], "fell"].mean()
    print(f"\nOf those enrolled, {before:.1%} had a fall. Of those left after dropna(), {df['fell'].mean():.1%}.")
    return w
