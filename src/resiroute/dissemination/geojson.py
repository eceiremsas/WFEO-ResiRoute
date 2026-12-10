"""GeoJSON layers (RFC 7946) for institutions, crews and the dashboard.

Coordinates are ``[lon, lat]``. Every feature collection carries its provenance label.
"""

from __future__ import annotations

from resiroute.engine.passability import PassabilityResult
from resiroute.engine.routing import Route
from resiroute.network.model import RoadNetwork


def _line(network: RoadNetwork, link_id: str) -> dict:
    return {"type": "LineString",
            "coordinates": [[lon, lat] for lat, lon in network.links[link_id].geometry]}


def _point(network: RoadNetwork, node_id: str) -> dict:
    n = network.nodes[node_id]
    return {"type": "Point", "coordinates": [n.lon, n.lat]}


def links_layer(network: RoadNetwork, passability: PassabilityResult | None, vehicle: str) -> dict:
    features = []
    for lid, link in network.links.items():
        props = {
            "link_id": lid,
            "name": link.name,
            "road_class": link.road_class,
            "district": link.district,
            "structure": link.structure,
            "hydro_kind": link.hydro.kind if link.hydro else None,
            "vehicle": vehicle,
            "status": "no_known_obstruction",
        }
        if passability is not None:
            props.update(passability.state(lid, vehicle).to_dict())
        features.append({"type": "Feature", "id": lid, "geometry": _line(network, lid),
                         "properties": props})
    provenance = passability.provenance.value if passability else network.provenance.value
    return {"type": "FeatureCollection", "features": features,
            "properties": {"layer": "links", "vehicle": vehicle, "provenance": provenance}}


def facilities_layer(network: RoadNetwork, covered: dict[str, bool] | None = None,
                     times_s: dict[str, float] | None = None) -> dict:
    features = []
    for f in network.facilities.values():
        props = {"facility_id": f.facility_id, "name": f.name, "kind": f.kind,
                 "district": f.district, "weight": round(f.weight, 3),
                 "person_weight": round(f.person_weight, 1)}
        if f.kind == "population":
            props["population"] = f.population  # for recipient estimates of a public alert
        if covered is not None:
            props["covered"] = covered.get(f.facility_id)
        if times_s is not None:
            t = times_s.get(f.facility_id)
            props["travel_time_min"] = None if t is None or t == float("inf") else round(t / 60, 1)
        features.append({"type": "Feature", "id": f.facility_id,
                         "geometry": _point(network, f.node), "properties": props})
    return {"type": "FeatureCollection", "features": features,
            "properties": {"layer": "facilities", "provenance": network.provenance.value}}


def stations_layer(network: RoadNetwork, positions: dict[str, str] | None = None) -> dict:
    features = [
        {"type": "Feature", "id": s.station_id, "geometry": _point(network, s.node),
         "properties": {"kind": "station", "station_type": s.kind, "name": s.name,
                        "district": s.district}}
        for s in network.stations.values()
    ]
    for t in network.teams.values():
        node = (positions or {}).get(t.team_id, t.node)
        features.append({"type": "Feature", "id": t.team_id, "geometry": _point(network, node),
                         "properties": {"kind": "team", "team_id": t.team_id,
                                        "vehicle_class": t.vehicle_class, "service": t.service,
                                        "moved": node != t.node, "home_node": t.node,
                                        "provenance": "synthetic"}})
    return {"type": "FeatureCollection", "features": features,
            "properties": {"layer": "stations_teams", "provenance": network.provenance.value}}


def route_feature(network: RoadNetwork, route: Route, vehicle: str) -> dict:
    coords: list[list[float]] = []
    for node in route.nodes:
        n = network.nodes[node]
        coords.append([n.lon, n.lat])
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"vehicle": vehicle, "provenance": network.provenance.value,
                           **route.to_dict()}}
