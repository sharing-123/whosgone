# Contributing

```
pip install -e ".[test]"
pytest -n auto
```

To follow another pandas method, add it to `OPERATIONS` in `tests/test_watch.py` first. That test runs the method with and without a watcher, on six kinds of index, and checks the lost rows against a hidden row number. Then write a function in `src/whosgone/watch.py` that returns which input rows survived, and register it in `_patch_pandas`.

A change to what gets reported needs one test where the tool must speak and one where it must stay quiet, both in `tests/test_findings.py`. If the false alarm rate could move, run `python showcase/evidence.py` again and commit the new numbers.

A report that is correct but annoying is a bug. Please open an issue with the code that caused it.
