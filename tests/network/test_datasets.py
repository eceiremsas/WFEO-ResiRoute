import gzip
import hashlib
import json
from importlib import resources

import networkx as nx
import pytest

from resiroute.flood.hydrology import LINK_KINDS
from resiroute.network.datasets import (
    ISTANBUL,
    dataset_sha256,
    known_datasets,
    load_dataset,
    shard_bytes,
)
from resiroute.provenance import Provenance

MAX_SHARD_BYTES = int(2.4 * 1024 * 1024)
DATA = resources.files("resiroute").joinpath("data", "istanbul")
HAS_ISTANBUL = DATA.joinpath("metadata.json").is_file()


def test_demo_dataset():
    net = load_dataset("demo")
    assert net.provenance is Provenance.SYNTHETIC
    assert len(net.nodes) == 168
    assert dataset_sha256("demo") == ""


def test_unknown_dataset_lists_known_names():
    with pytest.raises(KeyError) as exc:
        load_dataset("atlantis")
    for name in known_datasets():
        assert name in str(exc.value)
    with pytest.raises(KeyError):
        dataset_sha256("atlantis")


needs_istanbul = pytest.mark.skipif(not HAS_ISTANBUL, reason="Istanbul data set not built")


@pytest.fixture(scope="module")
def meta():
    return json.loads(DATA.joinpath("metadata.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def istanbul():
    return load_dataset(ISTANBUL)


@needs_istanbul
def test_istanbul_files_match_metadata(meta):
    blobs = shard_bytes(ISTANBUL)
    assert [f["name"] for f in meta["files"]]
    for spec, blob in zip(meta["files"], blobs, strict=True):
        assert len(blob) == spec["bytes"] <= MAX_SHARD_BYTES
        assert hashlib.sha256(blob).hexdigest() == spec["sha256"]
        json.loads(gzip.decompress(blob))
    assert hashlib.sha256(b"".join(blobs)).hexdigest() == meta["sha256"]
    assert dataset_sha256(ISTANBUL) == meta["sha256"]
    for name in ("name", "bbox", "osm_extract_date", "counts", "licence", "sources", "dem",
                 "assumptions"):
        assert name in meta


@needs_istanbul
def test_istanbul_counts_and_labels(meta, istanbul):
    c = meta["counts"]
    assert c["nodes"] == len(istanbul.nodes)
    assert c["links"] == len(istanbul.links)
    assert c["facilities"] == len(istanbul.facilities)
    assert c["stations"] == len(istanbul.stations)
    assert c["teams"] == len(istanbul.teams)
    assert istanbul.provenance is Provenance.MEASURED
    assert all(f.source.startswith("osm:") for f in istanbul.facilities.values())
    assert istanbul.staging_nodes and set(istanbul.staging_nodes) <= set(istanbul.nodes)
    min_lon, min_lat, max_lon, max_lat = meta["bbox"]
    lo_lon, lo_lat, hi_lon, hi_lat = istanbul.bounds()
    assert min_lon - 0.01 <= lo_lon and hi_lon <= max_lon + 0.01
    assert min_lat - 0.01 <= lo_lat and hi_lat <= max_lat + 0.01


@needs_istanbul
def test_istanbul_hydrology_and_geometry(meta, istanbul):
    kinds = {}
    for lid, link in istanbul.links.items():
        assert len(link.geometry) >= 2
        assert link.hydro is not None and link.hydro.link_id == lid
        assert link.hydro.kind in LINK_KINDS
        assert link.hydro.district == link.district
        kinds[link.hydro.kind] = kinds.get(link.hydro.kind, 0) + 1
        if link.hydro.kind == "underpass":
            assert link.hydro.inventory_geometry
    assert kinds.get("underpass", 0) == meta["counts"]["underpasses"] > 0
    assert kinds.get("sag", 0) == meta["counts"]["sags"]
    assert kinds.get("torrent", 0) == meta["counts"]["torrents"]


@needs_istanbul
def test_istanbul_largest_component(meta, istanbul):
    g = istanbul.base_graph()
    largest = max(nx.connected_components(g), key=len)
    share = len(largest) / g.number_of_nodes()
    assert share >= 0.9, f"largest connected component share {share:.3f}"
    assert all(f.node in largest for f in istanbul.facilities.values())
    assert all(t.node in largest for t in istanbul.teams.values())


@needs_istanbul
def test_istanbul_shards_carry_no_direction(istanbul):
    """The frozen v1.2 shards were built without ``oneway``: routing on them is undirected."""
    assert not istanbul.directed
