# Engine

`ENGINE.lock` and `engine-lock.json` are written by the `arcavex-workspace` skill's `engine_pin.py`.
Until that has run, this workspace renders with whatever `arcavex` is installed and
has no pin; run `arcavex doctor` and note the version in the handover.

One pin at a time. A template's verification record is valid only for the engine
it was produced under.
