"""Named road network data sets (contract C2).

``load_dataset(name)`` returns a :class:`~resiroute.network.model.RoadNetwork` without network
access:

* ``"demo"`` — the synthetic demonstration lattice (:func:`build_demo_network`);
* ``"istanbul-oct2026"`` — the OpenStreetMap network of the Istanbul urban area shipped as package
  data in ``resiroute/data/istanbul/`` (built by ``scripts/build_istanbul_network.py``).

The Istanbul network is stored as one or more gzip shards (``network.json.gz`` or
``network-00.json.gz``, ``network-01.json.gz``, ...) listed in ``metadata.json``. Each shard is a
compact JSON fragment of ``RoadNetwork.to_dict()``; the loader merges them (lists are concatenated,
scalars taken from the first shard that has them) before :meth:`RoadNetwork.from_dict`.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from collections.abc import Callable
from importlib import resources

from resiroute.network.demo import build_demo_network
from resiroute.network.model import RoadNetwork

ISTANBUL = "istanbul-oct2026"
_PACKAGE_DIRS: dict[str, tuple[str, ...]] = {ISTANBUL: ("data", "istanbul")}


def _data_dir(name: str):
    return resources.files("resiroute").joinpath(*_PACKAGE_DIRS[name])


def dataset_metadata(name: str) -> dict:
    """``metadata.json`` of a packaged data set (``{}`` for the demo)."""
    _check(name)
    if name == "demo":
        return {}
    return json.loads(_data_dir(name).joinpath("metadata.json").read_text(encoding="utf-8"))


def shard_bytes(name: str) -> list[bytes]:
    """Raw bytes of the network shards of ``name``, in the order listed in the metadata."""
    meta = dataset_metadata(name)
    root = _data_dir(name)
    return [root.joinpath(f["name"]).read_bytes() for f in meta["files"]]


def merge_fragments(fragments: list[dict]) -> dict:
    """Merge ``RoadNetwork.to_dict()`` fragments: lists concatenate, scalars keep the first."""
    merged: dict = {}
    for frag in fragments:
        for key, value in frag.items():
            if isinstance(value, list):
                merged.setdefault(key, []).extend(value)
            else:
                merged.setdefault(key, value)
    return merged


def _load_packaged(name: str) -> RoadNetwork:
    meta = dataset_metadata(name)
    blobs = shard_bytes(name)
    for spec, blob in zip(meta["files"], blobs, strict=True):
        if hashlib.sha256(blob).hexdigest() != spec["sha256"]:
            raise ValueError(f"{name}: shard {spec['name']} does not match its SHA-256")
    return RoadNetwork.from_dict(merge_fragments([json.loads(gzip.decompress(b)) for b in blobs]))


_LOADERS: dict[str, Callable[[], RoadNetwork]] = {
    "demo": build_demo_network,
    ISTANBUL: lambda: _load_packaged(ISTANBUL),
}


def known_datasets() -> list[str]:
    return sorted(_LOADERS)


def _check(name: str) -> None:
    if name not in _LOADERS:
        raise KeyError(f"unknown data set '{name}'; known data sets: {', '.join(known_datasets())}")


def load_dataset(name: str) -> RoadNetwork:
    """Load a named road network without network access.

    Raises:
        KeyError: If ``name`` is not a known data set (the message lists the known names).
    """
    _check(name)
    return _LOADERS[name]()


def dataset_sha256(name: str) -> str:
    """SHA-256 of the concatenated shard bytes, as in metadata.json ("" for the demo).

    A packaging checksum. The preregistration pins the content instead
    (``validation.measured.network_fingerprint``), which does not change with gzip or sharding.
    """
    _check(name)
    if name == "demo":
        return ""
    return dataset_metadata(name)["sha256"]
