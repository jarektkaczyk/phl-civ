"""A minimal OpenStreetMap PBF reader (standard library only: struct and zlib).

read_pbf(path, kind_of) returns the objects that kind_of(type, tags) assigns to a layer, in the shape of an Overpass
"out tags geom" answer: nodes {type, id, tags, lat, lon}; ways {type, id, tags, geometry: [{lat, lon}]}; relations
{type, id, tags, members: [{type, ref, role, geometry}]} (member way geometry only for the layers in
`relation_layers`; other relations keep their tags only).

Three passes over the file: relations (to learn which member ways they need), ways (to learn which nodes they
need), then nodes. Format: https://wiki.openstreetmap.org/wiki/PBF_Format
"""

from __future__ import annotations

import datetime
import struct
import zlib
from pathlib import Path


def _varint(buf: bytes, i: int) -> tuple[int, int]:
    shift = result = 0
    while True:
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if b < 0x80:
            return result, i
        shift += 7


def _fields(buf: bytes):
    """(field number, wire type, value) of a protobuf message; length-delimited values are bytes."""
    i, n = 0, len(buf)
    while i < n:
        key, i = _varint(buf, i)
        f, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(buf, i)
        elif wt == 2:
            ln, i = _varint(buf, i)
            v = buf[i:i + ln]
            i += ln
        elif wt == 1:
            v = buf[i:i + 8]
            i += 8
        elif wt == 5:
            v = buf[i:i + 4]
            i += 4
        else:
            raise ValueError(f"wire type {wt}")
        yield f, wt, v


def _packed(buf: bytes) -> list[int]:
    out = []
    append = out.append
    i, n = 0, len(buf)
    while i < n:
        b = buf[i]
        i += 1
        if b < 0x80:
            append(b)
            continue
        result, shift = b & 0x7F, 7
        while True:
            b = buf[i]
            i += 1
            result |= (b & 0x7F) << shift
            if b < 0x80:
                break
            shift += 7
        append(result)
    return out


def _zz(v: int) -> int:
    return (v >> 1) ^ -(v & 1)


def _delta(vals: list[int]) -> list[int]:
    out, acc = [], 0
    for v in vals:
        acc += (v >> 1) ^ -(v & 1)
        out.append(acc)
    return out


def _blocks(path: Path):
    """(type, decompressed bytes) of each blob."""
    with open(path, "rb") as fh:
        while True:
            head = fh.read(4)
            if len(head) < 4:
                return
            (hlen,) = struct.unpack(">I", head)
            btype, size = None, 0
            for f, _, v in _fields(fh.read(hlen)):
                if f == 1:
                    btype = v.decode()
                elif f == 3:
                    size = v
            raw = zdata = None
            for f, _, v in _fields(fh.read(size)):
                if f == 1:
                    raw = v
                elif f == 3:
                    zdata = v
            yield btype, raw if raw is not None else zlib.decompress(zdata)


def _block_parts(data: bytes):
    strings, groups = [], []
    gran, lat_off, lon_off = 100, 0, 0
    for f, _, v in _fields(data):
        if f == 1:
            strings = [s.decode("utf-8", "replace") for ff, _, s in _fields(v) if ff == 1]
        elif f == 2:
            groups.append(v)
        elif f == 17:
            gran = v
        elif f == 19:
            lat_off = v
        elif f == 20:
            lon_off = v
    return strings, groups, gran, lat_off, lon_off


def _tags(strings, keys: bytes, vals: bytes) -> dict:
    if not keys:
        return {}
    return {strings[k]: strings[v] for k, v in zip(_packed(keys), _packed(vals))}


def _message(v: bytes, wanted: tuple[int, ...]) -> dict[int, object]:
    out = {}
    for f, _, vv in _fields(v):
        if f in wanted:
            out[f] = vv
    return out


def read_pbf(path, kind_of, relation_layers=frozenset()) -> tuple[str | None, dict[str, list[dict]]]:
    path = Path(path)
    layers: dict[str, list[dict]] = {}
    stamp = None
    rels: list[dict] = []
    want_way_ids: set[int] = set()
    # Pass 1: the header timestamp and the relations.
    for btype, data in _blocks(path):
        if btype == "OSMHeader":
            for f, _, v in _fields(data):
                if f == 32:  # osmosis_replication_timestamp
                    stamp = datetime.datetime.fromtimestamp(v, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            continue
        strings, groups, *_ = _block_parts(data)
        for g in groups:
            if g[:1] != b"\x22":  # a group holds one kind of object; relations are field 4
                continue
            for f, _, v in _fields(g):
                if f != 4:
                    continue
                m = _message(v, (1, 2, 3, 8, 9, 10))
                tags = _tags(strings, m.get(2, b""), m.get(3, b""))
                kind = kind_of("relation", tags)
                if not kind:
                    continue
                el = {"type": "relation", "id": m.get(1, 0), "tags": tags}
                if kind in relation_layers:
                    tnames = ("node", "way", "relation")
                    el["members"] = [{"type": tnames[t], "ref": mid, "role": strings[r]} for t, mid, r in
                                     zip(_packed(m.get(10, b"")), _delta(_packed(m.get(9, b""))), _packed(m.get(8, b"")))]
                    want_way_ids.update(x["ref"] for x in el["members"] if x["type"] == "way")
                rels.append(el)
                layers.setdefault(kind, []).append(el)
    # Pass 2: ways.
    ways: dict[int, list[int]] = {}
    way_els: list[dict] = []
    for btype, data in _blocks(path):
        if btype != "OSMData":
            continue
        strings, groups, *_ = _block_parts(data)
        for g in groups:
            if g[:1] != b"\x1a":  # ways are field 3
                continue
            for f, _, v in _fields(g):
                if f != 3:
                    continue
                m = _message(v, (1, 2, 3, 8))
                wid = m.get(1, 0)
                member = wid in want_way_ids
                if not member and not m.get(2):
                    continue
                tags = _tags(strings, m.get(2, b""), m.get(3, b""))
                kind = kind_of("way", tags)
                if not kind and not member:
                    continue
                ways[wid] = _delta(_packed(m.get(8, b"")))
                if kind:
                    el = {"type": "way", "id": wid, "tags": tags, "_refs": ways[wid]}
                    way_els.append(el)
                    layers.setdefault(kind, []).append(el)
    need = {n for refs in ways.values() for n in refs}
    # Pass 3: nodes (positions of the needed nodes, and the tagged nodes of a layer).
    pos: dict[int, tuple[float, float]] = {}
    for btype, data in _blocks(path):
        if btype != "OSMData":
            continue
        strings, groups, gran, lat_off, lon_off = _block_parts(data)
        for g in groups:
            if g[:1] not in (b"\x12", b"\x0a"):  # dense nodes (field 2) or plain nodes (field 1)
                continue
            for f, _, v in _fields(g):
                if f == 2:
                    m = _message(v, (1, 8, 9, 10))
                    id_list = _delta(_packed(m.get(1, b"")))
                    kvl = _packed(m[10]) if m.get(10) else []
                    keep = {}
                    if kvl:
                        k = 0
                        for n_i in range(len(id_list)):
                            if kvl[k] == 0:
                                k += 1
                                continue
                            t = {}
                            while kvl[k] != 0:
                                t[strings[kvl[k]]] = strings[kvl[k + 1]]
                                k += 2
                            k += 1
                            if kind_of("node", t):
                                keep[n_i] = t
                    hit = [n_i for n_i, nid in enumerate(id_list) if nid in need]
                    if not hit and not keep:
                        continue
                    lat_l = _delta(_packed(m.get(8, b"")))
                    lon_l = _delta(_packed(m.get(9, b"")))
                    for n_i in hit:
                        pos[id_list[n_i]] = (1e-9 * (lat_off + gran * lat_l[n_i]), 1e-9 * (lon_off + gran * lon_l[n_i]))
                    for n_i, t in keep.items():
                        layers.setdefault(kind_of("node", t), []).append({
                            "type": "node", "id": id_list[n_i], "tags": t,
                            "lat": round(1e-9 * (lat_off + gran * lat_l[n_i]), 7),
                            "lon": round(1e-9 * (lon_off + gran * lon_l[n_i]), 7)})
                elif f == 1:
                    m = _message(v, (1, 2, 3, 8, 9))
                    nid = _zz(m.get(1, 0))
                    la = 1e-9 * (lat_off + gran * _zz(m.get(8, 0)))
                    lo = 1e-9 * (lon_off + gran * _zz(m.get(9, 0)))
                    if nid in need:
                        pos[nid] = (la, lo)
                    tags = _tags(strings, m.get(2, b""), m.get(3, b""))
                    kind = kind_of("node", tags) if tags else None
                    if kind:
                        layers.setdefault(kind, []).append({"type": "node", "id": nid, "tags": tags,
                                                            "lat": round(la, 7), "lon": round(lo, 7)})

    def geom(refs):
        return [{"lat": round(pos[n][0], 7), "lon": round(pos[n][1], 7)} for n in refs if n in pos]

    for el in way_els:
        el["geometry"] = geom(el.pop("_refs"))
    for el in rels:
        for x in el.get("members") or []:
            if x["type"] == "way" and x["ref"] in ways:
                x["geometry"] = geom(ways[x["ref"]])
    return stamp, layers
