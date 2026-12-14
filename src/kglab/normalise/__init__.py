"""Normalisers: raw source records (as cached) to typed, validated Python records, one module per source.

A normaliser never guesses. A value it cannot parse raises :class:`~kglab.normalise.errors.NormaliseError`
naming the record and the field; the batch run collects these and fails above a threshold, as validation does.
"""
